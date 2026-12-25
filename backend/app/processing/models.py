from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger, CheckConstraint, Date, DateTime, Float, ForeignKey, ForeignKeyConstraint,
    Identity, Index, Integer, Numeric, SmallInteger, String, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from ..database.base import Base


# Составной ключ не позволяет приписать строку датасету другой организации.
class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "organization_id"], ["datasets.id", "datasets.organization_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("dataset_id", "source_row_number", name="uq_transaction_row"),
        CheckConstraint("source_label IN (0, 1)", name="ck_transaction_label"),
        Index("ix_transaction_time", "dataset_id", "transaction_time"),
        Index("ix_transaction_currency", "dataset_id", "currency"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    organization_id: Mapped[int] = mapped_column(Integer)
    dataset_id: Mapped[int] = mapped_column(BigInteger)
    source_row_number: Mapped[int] = mapped_column(Integer)
    source_transaction_id: Mapped[str | None] = mapped_column(String(255))
    transaction_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    category: Mapped[str | None] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(String(500))
    source_label: Mapped[int | None] = mapped_column(SmallInteger)


class DatasetImportIssue(Base):
    __tablename__ = "dataset_import_issues"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "organization_id"], ["datasets.id", "datasets.organization_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("dataset_id", "row_number", name="uq_issue_row"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    organization_id: Mapped[int] = mapped_column(Integer)
    dataset_id: Mapped[int] = mapped_column(BigInteger)
    row_number: Mapped[int] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(String(250))


class Experiment(Base):
    __tablename__ = "ml_experiments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "organization_id"], ["datasets.id", "datasets.organization_id"],
            ondelete="CASCADE",
        ),
        Index("ix_experiment_dataset", "dataset_id", "created_at"),
        UniqueConstraint("id", "dataset_id", "organization_id", name="uq_experiment_dataset"),
        CheckConstraint("status IN ('pending', 'running', 'succeeded', 'failed')", name="ck_experiment_status"),
        Index("ix_experiment_status", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    organization_id: Mapped[int] = mapped_column(Integer)
    dataset_id: Mapped[int] = mapped_column(BigInteger)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    model_type: Mapped[str] = mapped_column(String(40))
    currency: Mapped[str | None] = mapped_column(String(3))
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    error_message: Mapped[str | None] = mapped_column(String(350))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    prediction_rows: Mapped[int] = mapped_column(Integer, server_default="0")
    train_rows: Mapped[int] = mapped_column(Integer, default=0)
    test_rows: Mapped[int] = mapped_column(Integer, default=0)
    hyperparameters: Mapped[dict] = mapped_column(JSONB)
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)
    deviations: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )


    @property
    def decision_threshold(self) -> float:
        return self.parameters.get("threshold", self.hyperparameters.get("threshold", 0.5))

    @property
    def feature_names(self) -> list:
        return self.parameters.get("names", [])

    @property
    def loss_history(self) -> list:
        return self.parameters.get("loss_history", [])


class Prediction(Base):
    """Связываем прогноз со строкой строго внутри датасета эксперимента."""

    __tablename__ = "predictions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["experiment_id", "dataset_id", "organization_id"],
            ["ml_experiments.id", "ml_experiments.dataset_id", "ml_experiments.organization_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["dataset_id", "source_row_number"], ["transactions.dataset_id", "transactions.source_row_number"],
            ondelete="CASCADE",
        ),
        CheckConstraint("probability BETWEEN 0 AND 1", name="ck_prediction_probability"),
        CheckConstraint("(probability IS NULL) <> (predicted_amount IS NULL)", name="ck_prediction_type"),
        Index("ix_prediction_risk", "experiment_id", "probability"),
        Index("ix_prediction_source", "dataset_id", "source_row_number"),
    )

    experiment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_row_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(BigInteger)
    organization_id: Mapped[int] = mapped_column(Integer)
    sample: Mapped[str] = mapped_column(String(12))
    predicted_amount: Mapped[float | None] = mapped_column(Float)
    probability: Mapped[float | None] = mapped_column(Float)


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "organization_id"], ["datasets.id", "datasets.organization_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("status IN ('pending', 'running', 'succeeded', 'failed')", name="ck_report_status"),
        Index("ix_report_dataset", "dataset_id", "created_at"),
        Index("ix_report_status", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    organization_id: Mapped[int] = mapped_column(Integer)
    dataset_id: Mapped[int] = mapped_column(BigInteger)
    created_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    report_type: Mapped[str] = mapped_column(String(24))
    filters: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    error_message: Mapped[str | None] = mapped_column(String(350))
    storage_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CurrencyRate(Base):
    __tablename__ = "currency_rates"

    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    requested_date: Mapped[date] = mapped_column(Date, primary_key=True)
    rate_date: Mapped[date] = mapped_column(Date)
    nominal: Mapped[int] = mapped_column(Integer)
    rubles: Mapped[Decimal] = mapped_column(Numeric(20, 6))
