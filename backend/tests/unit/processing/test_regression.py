from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from backend.app.processing.errors import InvalidDataError
from backend.app.processing.regression import train_regression
from backend.app.processing.schemas import ExperimentRequest


def row(i):
    return SimpleNamespace(
        source_row_number=i + 2, transaction_time=None, category="А" if i % 2 == 0 else "Б",
        amount=Decimal(100 if i % 2 == 0 else 10),
    )


def test_regression_learns_from_training_rows_only():
    rows = [row(i) for i in range(50)]
    config = ExperimentRequest(features="category")
    zone = ZoneInfo("UTC")
    result = train_regression(rows, config, zone)
    assert result["train_rows"] == 40
    assert result["test_rows"] == 10
    assert result["metrics"]["mae"] < 1
    assert result["metrics"]["r2"] > 0.99
    assert result["metrics"]["baseline_mae"] == 45

    rows[-1].amount = Decimal(9999)
    rows[-1].category = "Только в проверочном наборе"
    changed = train_regression(rows, config, zone)
    assert result["parameters"] == changed["parameters"]
    assert changed["deviations"][0]["row"] == 51
    assert changed["metrics"]["mae"] > 900


def test_undefined_r2_for_constant_test_amounts():
    rows = [row(i) for i in range(20)]
    for item in rows:
        item.amount = Decimal(42)
    result = train_regression(rows, ExperimentRequest(), ZoneInfo("UTC"))
    assert result["metrics"]["r2"] is None
    assert result["metrics"]["mae"] == 0


def test_rejects_small_or_uninformative_samples():
    with pytest.raises(InvalidDataError):
        train_regression([row(i) for i in range(9)], ExperimentRequest(), ZoneInfo("UTC"))
    with pytest.raises(InvalidDataError):
        train_regression([row(0) for _ in range(15)], ExperimentRequest(), ZoneInfo("UTC"))


def test_failed_training_reports_a_data_error():
    rows = [row(i) for i in range(20)]
    rows[0].amount = Decimal("NaN")
    with pytest.raises(InvalidDataError, match="Обучение расходится"):
        train_regression(rows, ExperimentRequest(), ZoneInfo("UTC"))
