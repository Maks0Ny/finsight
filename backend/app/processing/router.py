from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from ..auth.dependencies import get_current_user
from ..core.errors import ErrorResponse
from ..database.session import get_session
from ..datasets.models import Dataset
from ..datasets.schemas import DatasetResponse
from ..datasets.service import dataset_get
from ..users.models import User
from . import currency_rates, experiments, repository, reports, service
from .errors import AnalysisNotFoundError
from .schemas import (
    AnalyticsResponse, ApplyExperimentRequest, CurrencyProfile, CurrencySample, ExperimentRequest, ExperimentResponse, RateResponse,
    ImportIssueResponse, PageFilters, PredictionFilters, PredictionPage, ReportRequest, ReportResponse,
    TransactionFilters, TransactionPage, TransactionResponse,
)

router = APIRouter(
    prefix="/organizations/{organization_id}/datasets/{dataset_id}",
    tags=["Processing"],
)


csv_response = {
    200: {
        "description": "CSV в UTF-8 с разделителем ;",
        "content": {"text/csv": {"schema": {"type": "string", "format": "binary"}}},
    },
}


def readable_dataset(
    organization_id: int,
    dataset_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Dataset:
    return service.get_ready_dataset(db, organization_id, dataset_id, current_user.id)


def analyst_dataset(
    organization_id: int,
    dataset_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Dataset:
    return service.get_ready_dataset(db, organization_id, dataset_id, current_user.id, write=True)


@router.post("/process", response_model=DatasetResponse)
def process_file(
    organization_id: int,
    dataset_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return service.process_dataset(db, organization_id, dataset_id, current_user.id)


@router.get("/issues", response_model=list[ImportIssueResponse])
def list_issues(
    organization_id: int,
    dataset_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    dataset = dataset_get(db, current_user.id, dataset_id, organization_id)
    return repository.list_issues(db, dataset)


@router.get("/profile", response_model=list[CurrencyProfile])
def dataset_profile(dataset: Dataset = Depends(readable_dataset), db: Session = Depends(get_session)):
    return repository.currency_profiles(db, dataset)


@router.get("/transactions", response_model=TransactionPage)
def list_transactions(
    filters: Annotated[PageFilters, Query()],
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    return service.transactions_page(db, dataset, filters)


@router.get("/analytics", response_model=AnalyticsResponse)
def analytics(
    filters: Annotated[TransactionFilters, Query()],
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    return service.build_analytics(db, dataset, filters)


@router.get("/experiments/options", response_model=list[CurrencySample])
def experiment_options(dataset: Dataset = Depends(readable_dataset), db: Session = Depends(get_session)):
    return repository.currency_profiles(db, dataset, counts_only=True)


@router.get("/experiments", response_model=list[ExperimentResponse])
def list_experiments(
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    return repository.list_experiments(db, dataset)


@router.post(
    "/experiments", response_model=ExperimentResponse, status_code=status.HTTP_201_CREATED,
    summary="Запустить обучение модели и расчёт прогнозов",
)
def launch_experiment(
    data: ExperimentRequest,
    dataset: Dataset = Depends(analyst_dataset),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return experiments.run_experiment(db, dataset, current_user.id, data)


@router.get("/export/{report_type}", response_class=StreamingResponse, responses=csv_response)
def export(
    report_type: Literal["transactions", "categories"],
    filters: Annotated[TransactionFilters, Query()],
    dataset: Dataset = Depends(analyst_dataset),
    db: Session = Depends(get_session),
):
    lines = service.export_csv(db, dataset, filters, group=report_type == "categories")
    return StreamingResponse(
        lines,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{report_type}-{dataset.id}.csv"'},
    )


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
def transaction_detail(
    transaction_id: int,
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    row = repository.get_transaction(db, dataset, transaction_id)
    if row is None:
        raise AnalysisNotFoundError()
    return row


@router.get(
    "/transactions/{transaction_id}/conversion", response_model=RateResponse,
    summary="Пересчитать сумму в рубли по курсу Банка России на день операции",
    responses={503: {"model": ErrorResponse, "description": "Источник курса недоступен"}},
)
def convert_amount(
    transaction_id: int,
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    row = transaction_detail(transaction_id, dataset, db)
    return currency_rates.convert_transaction(db, dataset, row)


@router.get("/experiments/{experiment_id}", response_model=ExperimentResponse)
def experiment_detail(
    experiment_id: int,
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    return experiments.get_experiment(db, dataset, experiment_id)


@router.post(
    "/experiments/{experiment_id}/apply", response_model=ExperimentResponse, status_code=201,
    summary="Применить обученную модель к другому датасету организации",
)
def apply_experiment(
    experiment_id: int,
    data: ApplyExperimentRequest,
    dataset: Dataset = Depends(analyst_dataset),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return experiments.apply_experiment(db, dataset, current_user.id, experiment_id, data.dataset_id)


@router.get("/experiments/{experiment_id}/predictions", response_model=PredictionPage)
def prediction_list(
    experiment_id: int,
    filters: Annotated[PredictionFilters, Query()],
    dataset: Dataset = Depends(readable_dataset),
    db: Session = Depends(get_session),
):
    return experiments.predictions(db, dataset, experiment_id, filters)


@router.post(
    "/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED,
    summary="Подготовить CSV по всем строкам, подходящим под фильтры",
)
def request_report(
    data: ReportRequest,
    dataset: Dataset = Depends(analyst_dataset),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return reports.request_report(db, dataset, current_user.id, data)


@router.get("/reports", response_model=list[ReportResponse])
def list_reports(dataset: Dataset = Depends(analyst_dataset), db: Session = Depends(get_session)):
    return repository.list_reports(db, dataset)


@router.get("/reports/{report_id}", response_model=ReportResponse)
def report_detail(
    report_id: int,
    dataset: Dataset = Depends(analyst_dataset),
    db: Session = Depends(get_session),
):
    return reports.get_report(db, dataset, report_id)


@router.get("/reports/{report_id}/download", response_class=FileResponse, responses=csv_response)
def download_report(
    report_id: int,
    dataset: Dataset = Depends(analyst_dataset),
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    path = reports.download_path(db, dataset, report_id, current_user.id)
    return FileResponse(path, filename=f"finsight-{dataset.id}-{report_id}.csv", media_type="text/csv")
