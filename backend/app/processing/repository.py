from collections.abc import Iterator
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import String, and_, cast, delete, func, insert, or_, select
from sqlalchemy.orm import Session

from ..datasets.models import Dataset
from .models import DatasetImportIssue, Experiment, Prediction, Report, Transaction
from .schemas import ExperimentRequest, PageFilters, PredictionFilters, TransactionFilters


def lock_dataset(session: Session, organization_id: int, dataset_id: int) -> Dataset | None:
    # Параллельные запросы на обработку одного файла не должны удвоить строки.
    statement = select(Dataset).where(
        Dataset.organization_id == organization_id,
        Dataset.id == dataset_id,
    ).with_for_update().execution_options(populate_existing=True)
    return session.scalar(statement)


def insert_transactions(session: Session, rows: list[dict]) -> None:
    session.execute(insert(Transaction), rows, execution_options={"render_nulls": True})


def list_issues(session: Session, dataset: Dataset) -> list[DatasetImportIssue]:
    statement = select(DatasetImportIssue).where(
        DatasetImportIssue.organization_id == dataset.organization_id,
        DatasetImportIssue.dataset_id == dataset.id,
    ).order_by(DatasetImportIssue.row_number)
    return list(session.scalars(statement))


def dataset_conditions(dataset: Dataset):
    return [Transaction.organization_id == dataset.organization_id, Transaction.dataset_id == dataset.id]


def filtered_conditions(dataset: Dataset, filters: TransactionFilters, zone: ZoneInfo):
    conditions = dataset_conditions(dataset)
    if filters.row_number is not None:
        conditions.append(Transaction.source_row_number == filters.row_number)
    if filters.q and filters.q.strip():
        # При локали C функция lower в PostgreSQL меняет регистр лишь у ASCII.
        # Для названий и описаний используем Unicode-сопоставление PostgreSQL.
        query = filters.q.strip().lower()
        conditions.append(or_(
            Transaction.description.collate("und-x-icu").icontains(query, autoescape=True),
            Transaction.category.collate("und-x-icu").icontains(query, autoescape=True),
            Transaction.source_transaction_id.collate("und-x-icu").icontains(query, autoescape=True),
        ))
    if filters.category:
        conditions.append(Transaction.category == filters.category)
    if filters.currency:
        currency = None if filters.currency == "none" else filters.currency
        conditions.append(Transaction.currency == currency)
    if filters.date_from:
        conditions.append(Transaction.transaction_time >= datetime.combine(filters.date_from, time.min, zone))
    if filters.date_to:
        conditions.append(Transaction.transaction_time <= datetime.combine(filters.date_to, time.max, zone))
    if filters.source_label is not None:
        conditions.append(Transaction.source_label == filters.source_label)
    if filters.direction == "income":
        conditions.append(Transaction.amount > 0)
    if filters.direction == "expense":
        conditions.append(Transaction.amount < 0)
    if filters.amount_min is not None:
        conditions.append(Transaction.amount >= filters.amount_min)
    if filters.amount_max is not None:
        conditions.append(Transaction.amount <= filters.amount_max)
    return conditions


def list_transactions(session: Session, conditions: list, filters: PageFilters):
    order = {
        "row": Transaction.source_row_number,
        "newest": Transaction.transaction_time.desc().nullslast(),
        "oldest": Transaction.transaction_time.asc().nullslast(),
        "amount_desc": Transaction.amount.desc(),
        "amount_asc": Transaction.amount.asc(),
    }[filters.sort]
    statement = (
        select(Transaction).where(*conditions)
        .order_by(order, Transaction.id)
        .offset((filters.page - 1) * filters.page_size)
        .limit(filters.page_size)
    )
    return list(session.scalars(statement))


def stream_transactions(session: Session, conditions: list) -> Iterator[Transaction]:
    statement = (
        select(Transaction).where(*conditions)
        .order_by(Transaction.source_row_number)
        .execution_options(yield_per=1000)
    )
    yield from session.scalars(statement)


def currencies(session: Session, dataset: Dataset) -> list[str | None]:
    statement = (
        select(Transaction.currency).where(*dataset_conditions(dataset))
        .group_by(Transaction.currency)
        .order_by(func.count().desc(), Transaction.currency)
    )
    return list(session.scalars(statement))


def categories(session: Session, dataset: Dataset) -> list[str]:
    statement = (
        select(Transaction.category)
        .where(*dataset_conditions(dataset), Transaction.category.is_not(None))
        .group_by(Transaction.category)
        .order_by(func.count().desc(), Transaction.category)
        .limit(100)
    )
    return sorted(session.scalars(statement))


def cash_flows():
    amount = Transaction.amount
    return (
        func.coalesce(func.sum(amount).filter(amount > 0), 0).label("income"),
        func.coalesce(-func.sum(amount).filter(amount < 0), 0).label("expense"),
    )


def aggregate_transactions(session: Session, conditions: list):
    statement = select(
        func.count().label("total"),
        func.min(Transaction.currency).label("currency"),
        # Для ответа «одна валюта или несколько» достаточно сравнить крайние коды.
        (func.min(func.coalesce(Transaction.currency, "")) !=
         func.max(func.coalesce(Transaction.currency, ""))).label("mixed"),
        *cash_flows(),
        func.avg(Transaction.amount).label("average"),
        func.count(Transaction.source_label).label("labeled"),
        func.count().filter(Transaction.source_label == 1).label("flagged"),
        func.count(Transaction.transaction_time).label("dated"),
        func.min(Transaction.transaction_time).label("start"),
        func.max(Transaction.transaction_time).label("end"),
    ).where(*conditions)
    return session.execute(statement).one()


def aggregate_categories(session: Session, conditions: list, limit: int | None = None):
    volume = func.sum(func.abs(Transaction.amount)).label("volume")
    statement = (
        select(Transaction.category, func.count().label("count"), volume, *cash_flows())
        .where(*conditions)
        .group_by(Transaction.category)
        .order_by(volume.desc(), Transaction.category)
        .limit(limit)
        .execution_options(yield_per=1000)
    )
    return session.execute(statement).mappings()


def aggregate_timeline(session: Session, conditions: list, interval: str, zone: ZoneInfo):
    local_time = func.timezone(zone.key, Transaction.transaction_time)
    period = func.date_trunc(interval, local_time).label("date")
    statement = (
        select(period, *cash_flows())
        .where(*conditions, Transaction.transaction_time.is_not(None))
        .group_by(period)
        .order_by(period)
    )
    return list(session.execute(statement).mappings())


def training_rows(session: Session, dataset: Dataset, data: ExperimentRequest, limit: int):
    conditions = [*dataset_conditions(dataset), Transaction.currency == data.currency]
    statement = select(
        Transaction.source_row_number, Transaction.transaction_time,
        Transaction.category, Transaction.amount, Transaction.source_label,
    ).where(*conditions)
    if data.model_type == "linear_regression":
        return session.execute(statement.order_by(Transaction.source_row_number).limit(limit)).all()

    # Выбираем размеченные строки пропорционально частоте класса.
    # Для редкого класса оставляем хотя бы по одному примеру в train и test.
    counts = dict(session.execute(
        select(Transaction.source_label, func.count()).where(*conditions).group_by(Transaction.source_label)
    ).all())
    total = counts.get(0, 0) + counts.get(1, 0)
    if total <= limit:
        return session.execute(statement.where(Transaction.source_label.is_not(None))
                               .order_by(Transaction.source_row_number)).all()
    positives = min(limit - 2, max(2, round(counts.get(1, 0) * limit / total)))
    order = func.md5(cast(Transaction.source_row_number, String) + ":" + str(data.seed))
    rows = []
    for label, size in [(1, positives), (0, limit - positives)]:
        query = statement.where(Transaction.source_label == label).order_by(order, Transaction.id).limit(size)
        rows.extend(session.execute(query).all())
    return sorted(rows, key=lambda row: row.source_row_number)


def list_experiments(session: Session, dataset: Dataset) -> list[Experiment]:
    statement = (
        select(Experiment)
        .where(Experiment.organization_id == dataset.organization_id, Experiment.dataset_id == dataset.id)
        .order_by(Experiment.created_at.desc(), Experiment.id.desc()).limit(20)
    )
    return list(session.scalars(statement))


def clear_import(session: Session, dataset: Dataset):
    session.execute(delete(Transaction).where(*dataset_conditions(dataset)))
    session.execute(delete(DatasetImportIssue).where(
        DatasetImportIssue.organization_id == dataset.organization_id,
        DatasetImportIssue.dataset_id == dataset.id,
    ))


def get_experiment(session: Session, dataset: Dataset, experiment_id: int):
    return session.scalar(select(Experiment).where(
        Experiment.organization_id == dataset.organization_id,
        Experiment.dataset_id == dataset.id,
        Experiment.id == experiment_id,
    ))


def active_experiment(session: Session, dataset: Dataset, user_id: int, data: ExperimentRequest, options: dict):
    return session.scalar(select(Experiment).where(
        Experiment.organization_id == dataset.organization_id,
        Experiment.dataset_id == dataset.id,
        Experiment.created_by_user_id == user_id,
        Experiment.model_type == data.model_type,
        Experiment.currency == data.currency,
        Experiment.hyperparameters == options,
        Experiment.status.in_(("pending", "running")),
    ))


def inference_rows(session: Session, experiment: Experiment, after: int, limit: int):
    # Страницы по номеру строки позволяют делать commit между пакетами.
    statement = select(
        Transaction.source_row_number, Transaction.transaction_time, Transaction.category, Transaction.amount,
        Transaction.source_label,
    ).where(
        Transaction.dataset_id == experiment.dataset_id,
        Transaction.organization_id == experiment.organization_id,
        Transaction.currency == experiment.currency,
        Transaction.source_row_number > after,
    ).order_by(Transaction.source_row_number).limit(limit)
    return session.execute(statement).all()


def clear_predictions(session: Session, experiment: Experiment):
    session.execute(delete(Prediction).where(Prediction.experiment_id == experiment.id))
    experiment.prediction_rows = 0


def insert_predictions(session: Session, experiment: Experiment, rows: list):
    session.execute(insert(Prediction), rows, execution_options={"render_nulls": True})
    experiment.prediction_rows += len(rows)


def prediction_query(experiment: Experiment, filters: PredictionFilters):
    threshold = experiment.decision_threshold
    statement = select(Prediction, Transaction).join(Transaction, and_(
        Transaction.organization_id == Prediction.organization_id,
        Transaction.dataset_id == Prediction.dataset_id,
        Transaction.source_row_number == Prediction.source_row_number,
    )).where(
        Prediction.organization_id == experiment.organization_id,
        Prediction.dataset_id == experiment.dataset_id,
        Prediction.experiment_id == experiment.id,
    )
    if filters.min_risk is not None:
        statement = statement.where(Prediction.probability >= filters.min_risk)
    if filters.predicted_label is not None:
        selected = Prediction.probability >= threshold
        statement = statement.where(selected if filters.predicted_label else ~selected)
    if filters.sample:
        statement = statement.where(Prediction.sample == filters.sample)
    if experiment.model_type == "linear_regression":
        order = func.abs(Transaction.amount - Prediction.predicted_amount).desc()
    else:
        order = Prediction.probability.desc()
    return statement.order_by(order, Prediction.source_row_number)


def prediction_page(session: Session, experiment: Experiment, filters: PredictionFilters):
    query = prediction_query(experiment, filters)
    if filters.min_risk is None and filters.predicted_label is None and not filters.sample:
        # Воркер уже посчитал итоги при сохранении прогнозов.
        total = experiment.prediction_rows
        flagged = experiment.metrics.get("flagged")
    else:
        summary = select(
            func.count(Prediction.source_row_number),
            func.count().filter(Prediction.probability >= experiment.decision_threshold),
        ).where(query.whereclause)
        total, flagged = session.execute(summary).one()
    page = query.offset((filters.page - 1) * filters.page_size).limit(filters.page_size)
    return session.execute(page).all(), total, flagged


def get_report(session: Session, dataset: Dataset, report_id: int):
    return session.scalar(select(Report).where(
        Report.id == report_id, Report.organization_id == dataset.organization_id, Report.dataset_id == dataset.id,
    ))


def list_reports(session: Session, dataset: Dataset):
    statement = select(Report).where(
        Report.organization_id == dataset.organization_id, Report.dataset_id == dataset.id,
    ).order_by(Report.created_at.desc(), Report.id.desc()).limit(20)
    return list(session.scalars(statement))


def get_transaction(session: Session, dataset: Dataset, transaction_id: int):
    return session.scalar(select(Transaction).where(*dataset_conditions(dataset), Transaction.id == transaction_id))


def score_groups(session: Session, experiment: Experiment):
    # Для ROC AUC учитываем совпадающие оценки вместе и читаем их по возрастанию.
    query = prediction_query(experiment, PredictionFilters(sample="test"))
    groups = query.order_by(None).with_only_columns(
        Prediction.probability,
        func.count().filter(Transaction.source_label == 1),
        func.count().filter(Transaction.source_label == 0),
    ).group_by(Prediction.probability).order_by(Prediction.probability)
    return session.execute(groups.execution_options(yield_per=1000))


def regression_scores(session: Session, experiment: Experiment):
    query = prediction_query(experiment, PredictionFilters(sample="test"))
    difference = Transaction.amount - Prediction.predicted_amount
    summary = query.order_by(None).with_only_columns(
        func.avg(func.abs(difference)), func.avg(difference * difference),
        func.var_pop(Transaction.amount), func.avg(func.abs(Transaction.amount - experiment.parameters["mean"])),
    )
    return session.execute(summary).one(), session.execute(query.limit(10)).all()


def has_active_tasks(session: Session, dataset: Dataset) -> bool:
    for model in (Experiment, Report):
        statement = select(model.id).where(
            model.dataset_id == dataset.id, model.organization_id == dataset.organization_id,
            model.status.in_(("pending", "running")),
        ).limit(1)
        if session.scalar(statement):
            return True
    return False


def currency_profiles(session: Session, dataset: Dataset, counts_only=False):
    # Суммы в разных валютах не складываем. Интервалы определяем по модулю суммы.
    amount = func.abs(Transaction.amount)
    external_id = Transaction.source_transaction_id
    query = select(
        Transaction.currency,
        func.count().label("rows"),
        func.count(Transaction.source_label).label("labeled"),
        func.count().filter(Transaction.source_label == 1).label("positives"),
    ).where(*dataset_conditions(dataset)).group_by(Transaction.currency).order_by(func.count().desc())
    if counts_only:
        return session.execute(query).mappings().all()
    query = query.add_columns(
        func.count(Transaction.transaction_time).label("dated"),
        func.count(func.distinct(Transaction.category)).label("categories"),
        (func.count(external_id) - func.count(func.distinct(external_id))).label("repeated_ids"),
        func.min(Transaction.amount).label("minimum"),
        func.max(Transaction.amount).label("maximum"),
        func.avg(Transaction.amount).label("average"),
        func.count().filter(amount < 100).label("under_100"),
        func.count().filter(amount >= 100, amount < 1000).label("under_1000"),
        func.count().filter(amount >= 1000, amount < 10000).label("under_10000"),
        func.count().filter(amount >= 10000).label("over_10000"),
    )
    return session.execute(query).mappings().all()
