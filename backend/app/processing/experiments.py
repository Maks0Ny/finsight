from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..datasets.models import Dataset
from ..organizations.repository import record_event
from . import repository, service
from .errors import AnalysisNotFoundError, AnalysisNotReadyError, InvalidDataError
from .models import Experiment
from .queue import submit
from .regression import (
    MAX_TRAINING_ROWS, explain, external_classification_metrics, predict_batch, restore_model, train_model,
)
from .schemas import ExperimentRequest, PredictionFilters, PredictionPage, PredictionResponse


def apply_experiment(session: Session, dataset: Dataset, user_id: int, experiment_id: int, target_id: int):
    source = checked_predictions(session, dataset, experiment_id, PredictionFilters())
    if source.hyperparameters.get("source_experiment_id"):
        raise InvalidDataError("Выберите исходный эксперимент обучения.")
    if dataset.id == target_id:
        raise InvalidDataError("Для проверки выберите другой датасет.")
    target = service.get_ready_dataset(session, dataset.organization_id, target_id, user_id, write=True)
    if source.currency not in repository.currencies(session, target):
        raise InvalidDataError("В выбранном датасете нет операций в валюте модели.")
    data = ExperimentRequest(model_type=source.model_type, currency=source.currency, **source.hyperparameters)
    return run_experiment(session, target, user_id, data, source)


def run_experiment(
    session: Session, dataset: Dataset, user_id: int, data: ExperimentRequest, source: Experiment | None = None,
) -> Experiment:
    # Повторный клик во время обучения возвращает ID уже запущенной задачи.
    dataset = repository.lock_dataset(session, dataset.organization_id, dataset.id)
    if not dataset or dataset.archived_at is not None:
        raise AnalysisNotFoundError()
    options = data.model_dump(exclude={"currency", "model_type"})
    if source:
        options.update(source_experiment_id=source.id, source_dataset_id=source.dataset_id)
    existing = repository.active_experiment(session, dataset, user_id, data, options)
    if existing:
        return existing

    experiment = Experiment(
        organization_id=dataset.organization_id, dataset_id=dataset.id,
        created_by_user_id=user_id, currency=data.currency, model_type=data.model_type,
        hyperparameters=options,
        parameters=source.parameters if source else {},
        train_rows=source.train_rows if source else 0,
    )
    session.add(experiment)
    session.flush()
    record_event(session, dataset.organization_id, user_id, "experiment.requested", experiment.id)
    return submit(session, "experiment", experiment)


def train_experiment(session: Session, experiment: Experiment):
    actor = experiment.created_by_user_id
    dataset = service.get_ready_dataset(session, experiment.organization_id, experiment.dataset_id, actor, write=True)
    external = "source_experiment_id" in experiment.hyperparameters
    repository.clear_predictions(session, experiment)
    experiment.status = "running"
    experiment.started_at = datetime.now(timezone.utc)
    experiment.error_message = None
    session.commit()

    samples = {}
    if external:
        # Параметры, порядок признаков и масштабы перенесены с обучения без изменений.
        experiment.test_rows = 0
    else:
        data = ExperimentRequest(
            model_type=experiment.model_type, currency=experiment.currency, **experiment.hyperparameters,
        )
        rows = repository.training_rows(session, dataset, data, MAX_TRAINING_ROWS)
        zone = service.organization_zone(session, dataset)
        session.commit()
        result, samples = train_model(rows, data, zone)
        experiment.train_rows = result["train_rows"]
        experiment.test_rows = result["test_rows"]
        experiment.parameters = result["parameters"]
        experiment.deviations = result["deviations"]
        experiment.metrics = result["metrics"]
        session.commit()

    # Загружаем модель из сохранённых параметров и применяем ко всей валюте,
    # в том числе к операциям без метки, которые не участвовали в классификации.
    model = restore_model(experiment.model_type, experiment.parameters)
    is_linear = experiment.model_type == "linear_regression"
    threshold = experiment.decision_threshold
    last_row = 0
    flagged = 0
    while True:
        batch = repository.inference_rows(session, experiment, last_row, service.BATCH_SIZE)
        if not batch:
            break
        estimates = predict_batch(model, experiment.parameters, batch)
        predictions = []
        for row, value in zip(batch, estimates):
            sample = samples.get(row.source_row_number, "inference")
            if external and (is_linear or row.source_label is not None):
                sample = "test"
                experiment.test_rows += 1
            if not is_linear and value >= threshold:
                flagged += 1
            predictions.append({
                "experiment_id": experiment.id, "dataset_id": dataset.id,
                "organization_id": dataset.organization_id, "source_row_number": row.source_row_number,
                "sample": sample,
                "predicted_amount": float(value) if is_linear else None,
                "probability": None if is_linear else float(value),
            })
        repository.insert_predictions(session, experiment, predictions)
        last_row = batch[-1].source_row_number
        session.commit()

    if external:
        if is_linear:
            evaluate_external_amounts(session, experiment)
        else:
            experiment.metrics = external_classification_metrics(repository.score_groups(session, experiment), threshold)
    if not is_linear:
        experiment.metrics = {**experiment.metrics, "flagged": flagged}
    experiment.status = "succeeded"
    experiment.completed_at = datetime.now(timezone.utc)
    record_event(session, dataset.organization_id, actor, "experiment.succeeded", experiment.id)
    session.commit()


def evaluate_external_amounts(session: Session, experiment: Experiment):
    (mae, mse, variance, baseline), rows = repository.regression_scores(session, experiment)
    experiment.metrics = {
        "mae": float(mae), "mse": float(mse), "rmse": float(mse) ** 0.5,
        "r2": 1 - float(mse) / float(variance) if variance else None,
        "baseline_mae": float(baseline),
    }
    experiment.deviations = [
        {"row": row.source_row_number, "actual": str(row.amount), "predicted": prediction.predicted_amount,
         "difference": float(row.amount) - prediction.predicted_amount}
        for prediction, row in rows
    ]


def get_experiment(session: Session, dataset: Dataset, experiment_id: int):
    experiment = repository.get_experiment(session, dataset, experiment_id)
    if not experiment:
        raise AnalysisNotFoundError()
    return experiment


def checked_predictions(session: Session, dataset: Dataset, experiment_id: int, filters: PredictionFilters):
    experiment = get_experiment(session, dataset, experiment_id)
    if experiment.status != "succeeded":
        raise AnalysisNotReadyError()
    if not experiment.prediction_rows:
        raise InvalidDataError("Для получения прогнозов запустите эксперимент заново.")
    if experiment.model_type == "linear_regression" and (
        filters.min_risk is not None or filters.predicted_label is not None
    ):
        raise InvalidDataError("У линейной регрессии нет вероятностей классов.")
    return experiment


def predictions(session: Session, dataset: Dataset, experiment_id: int, filters: PredictionFilters):
    experiment = checked_predictions(session, dataset, experiment_id, filters)
    rows, total, flagged = repository.prediction_page(session, experiment, filters)
    model = restore_model(experiment.model_type, experiment.parameters)
    threshold = experiment.decision_threshold
    items = []
    for prediction, transaction in rows:
        probability = prediction.probability
        amount = prediction.predicted_amount
        items.append(PredictionResponse(
            transaction=transaction, sample=prediction.sample, probability=probability,
            predicted_label=int(probability >= threshold) if probability is not None else None,
            predicted_amount=amount, difference=float(transaction.amount) - amount if amount is not None else None,
            explanation=explain(model, experiment.parameters, transaction),
        ))
    return PredictionPage(
        items=items, total=total, page=filters.page, page_size=filters.page_size,
        flagged=None if experiment.model_type == "linear_regression" else flagged,
    )
