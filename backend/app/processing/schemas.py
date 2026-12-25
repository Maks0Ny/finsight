from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ImportIssueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    row_number: int
    message: str


class TransactionFilters(BaseModel):
    q: str | None = Field(None, max_length=150)
    row_number: int | None = Field(None, ge=1, le=2_147_483_647, description="Строка CSV с учётом заголовка или номер операции XML с 1")
    category: str | None = Field(None, max_length=150)
    # Отсутствие фильтра означает все валюты, "none" — строки без валюты.
    currency: str | None = Field(None, pattern=r"^([A-Z]{3}|none)$")
    date_from: date | None = None
    date_to: date | None = None
    source_label: int | None = Field(None, ge=0, le=1)
    direction: Literal["income", "expense"] | None = None
    amount_min: Decimal | None = Field(None, max_digits=20, decimal_places=4)
    amount_max: Decimal | None = Field(None, max_digits=20, decimal_places=4)


class PageFilters(TransactionFilters):
    page: int = Field(1, ge=1, le=10_000_000)
    page_size: int = Field(25, ge=1, le=100)
    sort: Literal["row", "newest", "oldest", "amount_desc", "amount_asc"] = "row"


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_row_number: int
    source_transaction_id: str | None
    transaction_time: datetime | None
    amount: Decimal
    currency: str | None
    category: str | None
    description: str | None
    source_label: int | None


class Summary(BaseModel):
    total: int
    currency: str | None
    mixed: bool
    income: Decimal | None
    expense: Decimal | None
    balance: Decimal | None
    average: Decimal | None
    labeled: int
    flagged: int
    dated: int


class TransactionPage(BaseModel):
    items: list[TransactionResponse]
    page: int
    page_size: int
    summary: Summary
    categories: list[str]
    currencies: list[str | None]


class CategoryTotal(BaseModel):
    category: str | None
    count: int
    volume: Decimal
    income: Decimal
    expense: Decimal


class TimelinePoint(BaseModel):
    date: date
    income: Decimal
    expense: Decimal


class AnalyticsResponse(BaseModel):
    summary: Summary
    currencies: list[str | None]
    categories: list[CategoryTotal]
    timeline: list[TimelinePoint]
    interval: str


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_type: Literal["linear_regression", "logistic_regression", "decision_tree"] = "linear_regression"
    currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    features: Literal["calendar", "category", "both"] = "both"
    epochs: int = Field(100, ge=10, le=300)
    learning_rate: float = Field(0.05, ge=0.001, le=0.1)
    test_fraction: float = Field(0.2, ge=0.1, le=0.4)
    seed: int = Field(42, ge=0, le=2_147_483_647)
    balance_classes: bool = True
    auto_threshold: bool = False
    threshold: float = Field(0.5, ge=0.01, le=0.99)
    max_depth: int = Field(5, ge=1, le=8)
    min_samples_split: int = Field(4, ge=2, le=200)
    min_samples_leaf: int = Field(2, ge=1, le=100)
    loss: Literal["mse", "mae", "huber"] = "mse"
    regularization: Literal["none", "l1", "l2"] = "none"
    strength: float = Field(0.01, ge=0, le=1)


class ApplyExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: int = Field(gt=0)


class ExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int
    created_by_user_id: int
    model_type: str
    status: str
    error_message: str | None
    prediction_rows: int
    started_at: datetime | None
    completed_at: datetime | None
    currency: str | None
    train_rows: int
    test_rows: int
    hyperparameters: dict
    feature_names: list[str]
    loss_history: list[float]
    decision_threshold: float
    metrics: dict
    deviations: list[dict]
    created_at: datetime


class PredictionFilters(BaseModel):
    min_risk: float | None = Field(None, ge=0, le=1)
    predicted_label: int | None = Field(None, ge=0, le=1)
    sample: Literal["train", "test", "inference"] | None = None
    page: int = Field(1, ge=1, le=10_000_000)
    page_size: int = Field(25, ge=1, le=100)


class PredictionResponse(BaseModel):
    transaction: TransactionResponse
    sample: str
    probability: float | None
    predicted_label: int | None
    predicted_amount: float | None
    difference: float | None
    explanation: list[str]


class PredictionPage(BaseModel):
    items: list[PredictionResponse]
    total: int
    page: int
    page_size: int
    flagged: int | None


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_type: Literal["transactions", "categories", "predictions"]
    filters: TransactionFilters = Field(default_factory=TransactionFilters)
    experiment_id: int | None = Field(None, gt=0)
    prediction_filters: PredictionFilters = Field(default_factory=PredictionFilters)


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_id: int
    created_by_user_id: int
    report_type: str
    filters: dict
    status: str
    file_size_bytes: int
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class RateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    currency: str
    requested_date: date
    rate_date: date
    nominal: int
    rubles: Decimal
    amount_rub: Decimal


class CurrencySample(BaseModel):
    currency: str | None
    rows: int
    labeled: int
    positives: int


class CurrencyProfile(CurrencySample):
    dated: int
    categories: int
    repeated_ids: int
    minimum: Decimal
    maximum: Decimal
    average: Decimal
    under_100: int
    under_1000: int
    under_10000: int
    over_10000: int
