from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend.app.processing.service import fill_timeline, organization_zone


def test_unknown_stored_timezone_falls_back_to_utc():
    session = Mock()
    session.get.return_value = SimpleNamespace(timezone="Unknown/Zone")
    assert organization_zone(session, SimpleNamespace(organization_id=7)).key == "UTC"


@pytest.mark.parametrize("interval, first, missing, last", [
    ("day", "2024-02-28", "2024-02-29", "2024-03-01"),
    ("week", "2025-12-22", "2025-12-29", "2026-01-05"),
    ("month", "2025-12-01", "2026-01-01", "2026-02-01"),
    ("year", "2024-01-01", "2025-01-01", "2026-01-01"),
])
def test_missing_periods_have_zero_totals(interval, first, missing, last):
    rows = [
        {"date": first, "income": 10, "expense": 2},
        {"date": last, "income": 20, "expense": 3},
    ]
    points = fill_timeline(rows, interval)
    assert [point.date for point in points] == [date.fromisoformat(d) for d in (first, missing, last)]
    assert points[1].income == points[1].expense == 0
    assert sum(point.income for point in points) == 30
    assert sum(point.expense for point in points) == 5
