from datetime import datetime, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from ml.data.preprocessing.transactions import fit_preprocessor, transform


def test_calendar_uses_local_day_and_distinguishes_missing_date_from_midnight():
    rows = [
        # В Москве уже полночь субботы, в UTC ещё пятница.
        SimpleNamespace(transaction_time=datetime(2025, 1, 3, 21, tzinfo=timezone.utc), category=None),
        SimpleNamespace(transaction_time=datetime(2025, 1, 6, 3, tzinfo=timezone.utc), category=None),
        SimpleNamespace(transaction_time=None, category=None),
    ]
    config, _ = fit_preprocessor(rows, "calendar", False, ZoneInfo("Europe/Moscow"))

    # Час, выходной, наличие даты, ночь.
    np.testing.assert_allclose(transform(rows, config), [
        [0, 1, 1, 1],
        [6 / 23, 0, 1, 0],
        [0, 0, 0, 0],
    ])


def test_unknown_category_keeps_training_columns():
    rows = [SimpleNamespace(category=name) for name in ("Еда", "Такси", "Такси")]
    config, _ = fit_preprocessor(rows, "category", False, ZoneInfo("UTC"))

    other = [SimpleNamespace(category=name) for name in ("Еда", "Кино", "Такси")]
    np.testing.assert_array_equal(transform(other, config), [[0, 1], [0, 0], [1, 0]])


def test_category_only_training_requires_at_least_one_category():
    rows = [SimpleNamespace(category=None), SimpleNamespace(category="")]
    with pytest.raises(ValueError, match="Нет данных"):
        fit_preprocessor(rows, "category", False, ZoneInfo("UTC"))


def test_amount_scaling_preserves_sign_and_limits_outliers():
    rows = [SimpleNamespace(amount=value, category=None) for value in (-1, 1)]
    config, _ = fit_preprocessor(rows, "category", True, ZoneInfo("UTC"))

    other = [SimpleNamespace(amount=value) for value in (-10000, -1, 0, 1, 10000)]
    np.testing.assert_allclose(transform(other, config)[:, 0], [-5, -1, 0, 1, 5])
