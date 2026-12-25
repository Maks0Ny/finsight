"""Связь между операциями FinSight и моделями в каталоге ml."""

from zoneinfo import ZoneInfo

import numpy as np

from ml.data.preprocessing.transactions import fit_preprocessor, split_indices, transform
from ml.decision_tree.models.decision_tree import DecisionTreeClassifier
from ml.linear_regression.losses.MAE import MAELoss
from ml.linear_regression.losses.MSE import MSELoss
from ml.linear_regression.losses.huber import HuberLoss
from ml.linear_regression.metrics.MAE import mae
from ml.linear_regression.metrics.MSE import mse
from ml.linear_regression.metrics.R2 import r2
from ml.linear_regression.metrics.RMSE import rmse
from ml.linear_regression.models.linear_regression import LinearRegression
from ml.linear_regression.optimizers.gradient_descent import GradientDescent
from ml.linear_regression.regularization.L1Regularization import L1Regularization
from ml.linear_regression.regularization.L2Regularization import L2Regularization
from ml.linear_regression.training.trainer import Trainer
from ml.logistic_regression.losses.binary_cross_entropy import BinaryCrossEntropy
from ml.logistic_regression.metrics.classification import classification_metrics, metrics_from_counts, select_threshold
from ml.logistic_regression.models.logistic_regression import LogisticRegression

from .errors import InvalidDataError
from .schemas import ExperimentRequest

MAX_TRAINING_ROWS = 10_000


def train_model(rows: list, data: ExperimentRequest, zone: ZoneInfo) -> tuple[dict, dict]:
    classification = data.model_type != "linear_regression"
    if len(rows) < 10:
        message = "размеченных операций" if classification else "операций"
        raise InvalidDataError(f"Для эксперимента нужно не менее 10 {message} в одной валюте.")

    try:
        train, test = split_indices(rows, classification, data.test_fraction, data.seed)
        training = [rows[i] for i in train]
        config, names = fit_preprocessor(training, data.features, classification, zone)
        X = transform(rows, config)
    except ValueError as exc:
        raise InvalidDataError(str(exc)) from exc

    parameters = {"version": 1, "names": names, "preprocessing": config}
    if classification:
        target = np.array([row.source_label for row in rows], dtype=int)
        y = target[train]
    else:
        target = np.array([float(row.amount) for row in rows])
        mean = float(target[train].mean())
        scale = float(target[train].std()) or 1.0
        y = (target[train] - mean) / scale
        parameters.update(mean=mean, scale=scale)

    if data.model_type == "decision_tree":
        model = DecisionTreeClassifier(data.max_depth, data.min_samples_split, data.min_samples_leaf)
        model.fit(X[train], y)
        parameters["tree"] = model.root
    else:
        if classification:
            # У редкого класса каждое наблюдение получает больший вес.
            # Считаем веса по обучению, не меняя доли классов в проверке.
            weights = len(y) / (2 * np.bincount(y)) if data.balance_classes else np.ones(2)
            parameters["class_weights"] = weights.tolist()
            model, loss = LogisticRegression(), BinaryCrossEntropy(weights)
        else:
            model = LinearRegression()
            loss = {"mse": MSELoss, "mae": MAELoss, "huber": HuberLoss}[data.loss]()
        penalty = None
        if data.regularization == "l1":
            penalty = L1Regularization(data.strength)
        elif data.regularization == "l2":
            penalty = L2Regularization(data.strength)
        trainer = Trainer(model, loss, GradientDescent(data.learning_rate), data.epochs, penalty, data.seed)
        try:
            losses = trainer.fit(X[train], y)
        except ValueError as exc:
            raise InvalidDataError(str(exc)) from exc
        parameters.update(weights=model.weights.tolist(), bias=float(model.bias), loss_history=losses)

    actual = target[test]
    deviations = []
    if classification:
        probabilities = model.predict_proba(X[test])
        threshold = data.threshold
        if data.auto_threshold:
            threshold = select_threshold(y, model.predict_proba(X[train]))
        parameters["threshold"] = threshold
        metrics = classification_metrics(actual, probabilities, threshold)
        metrics["train_positives"] = int(y.sum())
    else:
        predicted = model.predict(X[test]) * scale + mean
        residuals = actual - predicted
        metrics = {
            "mae": mae(actual, predicted), "mse": mse(actual, predicted), "rmse": rmse(actual, predicted),
            "r2": r2(actual, predicted), "baseline_mae": mae(actual, mean),
        }
        for i in np.argsort(-np.abs(residuals))[:10]:
            row = rows[test[i]]
            deviations.append({
                "row": row.source_row_number, "actual": str(row.amount),
                "predicted": float(predicted[i]), "difference": float(residuals[i]),
            })

    samples = {rows[i].source_row_number: "train" for i in train}
    samples.update({rows[i].source_row_number: "test" for i in test})
    return {
        "model_type": data.model_type,
        "train_rows": len(train),
        "test_rows": len(test),
        "metrics": metrics,
        "hyperparameters": data.model_dump(exclude={"currency", "model_type"}),
        "parameters": parameters,
        "deviations": deviations,
    }, samples


def train_regression(rows: list, data: ExperimentRequest, zone: ZoneInfo) -> dict:
    result, _ = train_model(rows, data, zone)
    return result


def restore_model(model_type, parameters):
    # Только JSON, сформированный сервером. В файле нет исполняемого кода.
    if parameters.get("version") != 1:
        raise InvalidDataError("Для получения прогнозов запустите эксперимент заново.")
    if model_type == "decision_tree":
        model = DecisionTreeClassifier()
        model.root = parameters["tree"]
    else:
        model = LinearRegression() if model_type == "linear_regression" else LogisticRegression()
        model.weights = np.array(parameters["weights"])
        model.bias = parameters["bias"]
        model.is_fitted = True
    return model


def predict_batch(model, parameters, rows):
    X = transform(rows, parameters["preprocessing"])
    if parameters["preprocessing"]["classification"]:
        return model.predict_proba(X)
    return model.predict(X) * parameters["scale"] + parameters["mean"]


def explain(model, parameters, row) -> list[str]:
    features = transform([row], parameters["preprocessing"])[0]
    names = parameters["names"]
    if isinstance(model, DecisionTreeClassifier):
        return [
            f"{names[step['column']]} — {step['value']:.3g} {step['operator']} {step['threshold']:.3g}"
            for step in model.decision_path(features)
        ] or ["Дерево не нашло полезного разделения. Использована доля класса 1 в обучении."]
    # Для логистической модели вклады относятся к логиту до сигмоиды.
    contributions = features * model.weights * parameters.get("scale", 1.0)
    return [
        f"{names[i]} — вклад {contributions[i]:+.4g}"
        for i in np.argsort(-np.abs(contributions))[:3] if contributions[i] != 0
    ] or ["Для этой строки действует только базовая оценка модели."]


def external_classification_metrics(groups, threshold):
    """Те же метрики на отдельном CSV, без загрузки всего файла в память."""
    tp = tn = fp = fn = wins = 0
    for probability, positive, negative in groups:
        wins += positive * (tn + fp + negative / 2)
        if probability >= threshold:
            tp += positive
            fp += negative
        else:
            fn += positive
            tn += negative
    pairs = (tp + fn) * (tn + fp)
    auc = wins / pairs if pairs else None
    return metrics_from_counts(tp, tn, fp, fn, auc)
