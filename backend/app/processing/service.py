import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session

from ..datasets import service as datasets
from ..datasets.errors import DatasetNotFoundError
from ..datasets.models import Dataset
from ..organizations.models import Organization
from . import repository
from .csv_import import InvalidCSV, read_transactions
from .xml_import import InvalidXML, read_xml_transactions
from .errors import DatasetNotReadyError, InvalidDataError, InvalidFiltersError
from ..organizations.repository import record_event
from .models import DatasetImportIssue
from .queue import submit
from .schemas import (
    AnalyticsResponse, PageFilters, Summary, TimelinePoint, TransactionFilters, TransactionPage,
)

BATCH_SIZE = 1000
MAX_ISSUES = 100


def organization_zone(session: Session, dataset: Dataset) -> ZoneInfo:
    organization = session.get(Organization, dataset.organization_id)
    try:
        return ZoneInfo(organization.timezone)
    except (ValueError, ZoneInfoNotFoundError):
        return ZoneInfo("UTC")


def reset_import(session: Session, dataset: Dataset):
    # Строки доступны пользователю только после READY. При повторном запуске
    # удаляем незавершённые партии и заново считаем номера исходного файла.
    repository.clear_import(session, dataset)
    dataset.imported_rows = dataset.total_rows = dataset.valid_rows = dataset.invalid_rows = 0


def import_dataset(session: Session, dataset: Dataset) -> None:
    zone = organization_zone(session, dataset)
    path = datasets.RAW_DIRECTORY / dataset.storage_key
    keys = {"organization_id": dataset.organization_id, "dataset_id": dataset.id}
    reset_import(session, dataset)
    dataset.started_at = datetime.now(timezone.utc)
    dataset.completed_at = None
    dataset.attempt_number += 1
    dataset.error_message = None
    dataset.status = "validating"
    session.commit()

    batch = []
    metadata = {}
    try:
        reader = read_xml_transactions if dataset.format == "xml" else read_transactions
        for number, row, message in reader(path, zone, metadata):
            dataset.status = "importing"
            dataset.total_rows += 1
            if row is None:
                dataset.invalid_rows += 1
                if dataset.invalid_rows <= MAX_ISSUES:
                    session.add(DatasetImportIssue(**keys, row_number=number, message=message))
            else:
                batch.append({**keys, "source_row_number": number, **row})
            if dataset.total_rows % BATCH_SIZE == 0:
                save_batch(session, dataset, batch)

        if batch:
            save_batch(session, dataset, batch)
        dataset.adapter_name = metadata["adapter_name"]
        dataset.adapter_version = "1"
        dataset.status = "ready" if dataset.imported_rows else "invalid"
        if not dataset.imported_rows:
            dataset.error_message = "Нет корректных операций." if dataset.total_rows else "В файле нет операций."
    except (InvalidCSV, InvalidXML) as exc:
        # При ошибке структуры даже в самом конце частичная выписка не останется.
        session.rollback()
        reset_import(session, dataset)
        dataset.status = "invalid"
        dataset.error_message = str(exc)

    dataset.updated_at = dataset.completed_at = datetime.now(timezone.utc)
    record_event(session, dataset.organization_id, dataset.uploaded_by_user_id, "import." + dataset.status, dataset.id)
    session.commit()


def save_batch(session: Session, dataset: Dataset, batch: list):
    if batch:
        repository.insert_transactions(session, batch)
        dataset.imported_rows += len(batch)
        dataset.valid_rows = dataset.imported_rows
        batch.clear()
    dataset.updated_at = datetime.now(timezone.utc)
    session.commit()


def process_dataset(session: Session, organization_id: int, dataset_id: int, user_id: int) -> Dataset:
    datasets.require_dataset_access(session, organization_id, user_id, write=True)
    dataset = repository.lock_dataset(session, organization_id, dataset_id)
    if dataset is None or dataset.archived_at is not None:
        raise DatasetNotFoundError()
    if dataset.status not in {"uploaded", "failed"}:
        return dataset
    dataset.status = "uploaded"
    dataset.completed_at = None
    dataset.error_message = None
    record_event(session, organization_id, user_id, "import.requested", dataset.id)
    return submit(session, "import", dataset)


def get_ready_dataset(
    session: Session, organization_id: int, dataset_id: int, user_id: int, *, write: bool = False,
) -> Dataset:
    dataset = datasets.dataset_get(session, user_id, dataset_id, organization_id, write=write)
    if dataset.status != "ready":
        raise DatasetNotReadyError()
    return dataset


def checked_conditions(dataset: Dataset, filters: TransactionFilters, zone: ZoneInfo):
    if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
        raise InvalidFiltersError()
    if filters.amount_min is not None and filters.amount_max is not None and filters.amount_min > filters.amount_max:
        raise InvalidDataError("Минимальная сумма превышает максимальную.")
    return repository.filtered_conditions(dataset, filters, zone)


def build_summary(totals, filters: TransactionFilters) -> Summary:
    # Не суммируем разные валюты и строки с неизвестной валютой.
    mixed = bool(totals.mixed)
    currency = totals.currency if totals.total else filters.currency
    return Summary(
        total=totals.total, currency=None if mixed or currency == "none" else currency,
        mixed=mixed, income=None if mixed else totals.income, expense=None if mixed else totals.expense,
        balance=None if mixed else totals.income - totals.expense,
        average=None if mixed else totals.average,
        labeled=totals.labeled, flagged=totals.flagged, dated=totals.dated,
    )


def transactions_page(session: Session, dataset: Dataset, filters: PageFilters) -> TransactionPage:
    conditions = checked_conditions(dataset, filters, organization_zone(session, dataset))
    totals = repository.aggregate_transactions(session, conditions)
    return TransactionPage(
        items=repository.list_transactions(session, conditions, filters),
        page=filters.page, page_size=filters.page_size,
        summary=build_summary(totals, filters),
        categories=repository.categories(session, dataset),
        currencies=repository.currencies(session, dataset),
    )


def next_period(start: date, interval: str) -> date:
    if interval == "month":
        return (start + timedelta(days=32)).replace(day=1)
    if interval == "year":
        return start.replace(year=start.year + 1)
    return start + timedelta(days=7 if interval == "week" else 1)


def fill_timeline(rows, interval: str) -> list[TimelinePoint]:
    # GROUP BY пропускает периоды без операций. Для равномерной шкалы времени
    # восстанавливаем их между первой и последней датами выборки.
    points = []
    for row in rows:
        point = TimelinePoint.model_validate(row)
        if points:
            current = next_period(points[-1].date, interval)
            while current < point.date:
                points.append(TimelinePoint(date=current, income=0, expense=0))
                current = next_period(current, interval)
        points.append(point)
    return points


def build_analytics(session: Session, dataset: Dataset, filters: TransactionFilters) -> AnalyticsResponse:
    currencies = repository.currencies(session, dataset)
    if not filters.currency and currencies:
        filters = filters.model_copy(update={"currency": currencies[0] or "none"})
    zone = organization_zone(session, dataset)
    conditions = checked_conditions(dataset, filters, zone)
    totals = repository.aggregate_transactions(session, conditions)
    days = (totals.end - totals.start).days if totals.dated else 0
    interval = "day" if days < 62 else "week" if days < 365 else "month" if days < 1800 else "year"
    return AnalyticsResponse(
        summary=build_summary(totals, filters), currencies=currencies,
        categories=list(repository.aggregate_categories(session, conditions, limit=10)),
        timeline=fill_timeline(repository.aggregate_timeline(session, conditions, interval, zone), interval),
        interval=interval,
    )


def safe_cell(value: str | None) -> str:
    # Текст из загруженного файла не должен превращаться в формулы в Excel.
    value = value or ""
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\r", "\t", "\n")):
        return "'" + value
    return value


def export_csv(session: Session, dataset: Dataset, filters: TransactionFilters, group: bool):
    zone = organization_zone(session, dataset)
    conditions = checked_conditions(dataset, filters, zone)
    currency = filters.currency
    if group and not currency:
        currencies = repository.currencies(session, dataset)
        if len(currencies) > 1:
            raise InvalidDataError("Для отчёта по категориям выберите одну валюту.")
        currency = currencies[0] if currencies else None

    def lines():
        output = StringIO()
        writer = csv.writer(output, delimiter=";")
        output.write("\ufeff")
        if group:
            writer.writerow(["Категория", "Операции", "Поступления", "Расходы", "Оборот", "Валюта"])
            for index, item in enumerate(repository.aggregate_categories(session, conditions), 1):
                writer.writerow([
                    safe_cell(item["category"]), item["count"], item["income"], item["expense"],
                    item["volume"], "" if currency == "none" else currency,
                ])
                if index % BATCH_SIZE == 0:
                    yield output.getvalue()
                    output.seek(0)
                    output.truncate()
        else:
            writer.writerow(["ID", "Дата", "Описание", "Категория", "Сумма", "Валюта", "Метка источника"])
            for index, row in enumerate(repository.stream_transactions(session, conditions), 1):
                writer.writerow([
                    safe_cell(row.source_transaction_id) or row.source_row_number,
                    row.transaction_time.astimezone(zone).isoformat() if row.transaction_time else "",
                    safe_cell(row.description), safe_cell(row.category), row.amount, row.currency, row.source_label,
                ])
                if index % BATCH_SIZE == 0:
                    yield output.getvalue()
                    output.seek(0)
                    output.truncate()
        yield output.getvalue()

    return lines()
