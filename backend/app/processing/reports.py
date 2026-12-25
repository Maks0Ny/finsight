import csv
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..core.config import settings
from ..datasets.models import Dataset
from ..organizations.repository import record_event
from . import experiments, repository, service
from .errors import AnalysisNotFoundError, AnalysisNotReadyError, InvalidDataError
from .models import Report
from .queue import submit
from .schemas import ReportRequest

REPORT_DIRECTORY = settings.report_directory


def request_report(session: Session, dataset: Dataset, actor: int, data: ReportRequest):
    if data.report_type == "predictions":
        if data.experiment_id is None:
            raise InvalidDataError("Для отчёта с прогнозами выберите эксперимент.")
        experiments.checked_predictions(session, dataset, data.experiment_id, data.prediction_filters)
    else:
        # Валидация до постановки в очередь. Чтение самих строк начинается в воркере.
        service.export_csv(session, dataset, data.filters, data.report_type == "categories")

    dataset = repository.lock_dataset(session, dataset.organization_id, dataset.id)
    if dataset is None or dataset.archived_at is not None:
        raise AnalysisNotFoundError()
    report = Report(
        organization_id=dataset.organization_id, dataset_id=dataset.id, created_by_user_id=actor,
        report_type=data.report_type, filters=data.model_dump(mode="json", exclude={"report_type"}, exclude_defaults=True),
    )
    session.add(report)
    session.flush()
    record_event(session, dataset.organization_id, actor, "report.requested", report.id)
    return submit(session, "report", report)


def write_predictions(session: Session, dataset: Dataset, data: ReportRequest, output):
    experiment = experiments.checked_predictions(session, dataset, data.experiment_id, data.prediction_filters)
    rows = repository.prediction_query(experiment, data.prediction_filters).execution_options(yield_per=1000)
    threshold = experiment.decision_threshold
    output.write("\ufeff")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["Номер в источнике", "Описание", "Валюта", "Сумма", "Метка источника",
                     "Оценка суммы", "Вероятность класса 1", "Прогноз класса", "Выборка"])
    for prediction, transaction in session.execute(rows):
        probability = prediction.probability
        writer.writerow([
            transaction.source_row_number, service.safe_cell(transaction.description), transaction.currency,
            transaction.amount, transaction.source_label, prediction.predicted_amount, probability,
            int(probability >= threshold) if probability is not None else "", prediction.sample,
        ])


def build_report(session: Session, report: Report):
    actor = report.created_by_user_id
    dataset = service.get_ready_dataset(session, report.organization_id, report.dataset_id, actor, write=True)
    report.status = "running"
    report.started_at = datetime.now(timezone.utc)
    session.commit()

    data = ReportRequest(report_type=report.report_type, **report.filters)
    key = f"{dataset.organization_id}/{report.id}.csv"
    path = REPORT_DIRECTORY / key
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".part")
    try:
        with temporary.open("w", encoding="utf-8", newline="") as output:
            if data.report_type == "predictions":
                write_predictions(session, dataset, data, output)
            else:
                output.writelines(service.export_csv(session, dataset, data.filters, data.report_type == "categories"))
        temporary.replace(path)
        report.storage_key = key
        report.file_size_bytes = path.stat().st_size
        report.status = "succeeded"
        report.completed_at = datetime.now(timezone.utc)
        record_event(session, dataset.organization_id, actor, "report.succeeded", report.id)
        session.commit()
    finally:
        temporary.unlink(missing_ok=True)


def get_report(session: Session, dataset: Dataset, report_id: int):
    report = repository.get_report(session, dataset, report_id)
    if report is None:
        raise AnalysisNotFoundError()
    return report


def download_path(session: Session, dataset: Dataset, report_id: int, actor: int):
    report = get_report(session, dataset, report_id)
    if report.status != "succeeded" or not report.storage_key:
        raise AnalysisNotReadyError()
    path = REPORT_DIRECTORY / report.storage_key
    if not path.is_file():
        raise AnalysisNotFoundError()
    record_event(session, dataset.organization_id, actor, "report.download", report_id)
    session.commit()
    return path
