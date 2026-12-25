from datetime import date
from unittest.mock import Mock

import pytest

from backend.app.processing.currency_rates import get_daily_rate, parse_rate
from backend.app.processing.errors import InvalidDataError


@pytest.mark.parametrize("day", [date(1991, 12, 31), date.max])
def test_dates_outside_rate_history_are_rejected_before_lookup(day):
    session = Mock()
    with pytest.raises(InvalidDataError, match="недоступен"):
        get_daily_rate(session, "USD", day)
    session.get.assert_not_called()


@pytest.mark.parametrize("body", [
    b"<!DOCTYPE ValCurs><ValCurs/>", b"<ValCurs/>",
    b'<ValCurs Date="01.01.2030"><Valute/></ValCurs>',
    b'<ValCurs Date="01.01.2020"><Valute><CharCode>EUR</CharCode><Value>NaN</Value></Valute></ValCurs>',
])
def test_bad_xml(body):
    with pytest.raises(ValueError):
        parse_rate(body, "EUR", date(2025, 1, 1))
