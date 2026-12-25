from contextlib import nullcontext
from unittest.mock import Mock

import httpx
import pytest

from backend.app.processing import currency_rates
from backend.tests.integration.helpers import new_organization, new_user, upload


XML = b"""<?xml version="1.0" encoding="windows-1251"?>
<ValCurs Date="07.03.2025">
  <Valute><CharCode>USD</CharCode><Nominal>1</Nominal><Value>88,55</Value></Valute>
  <Valute><CharCode>JPY</CharCode><Nominal>100</Nominal><Value>59,8500</Value></Valute>
</ValCurs>"""


def reply(body):
    response = httpx.Response(200, content=body, request=httpx.Request("GET", currency_rates.DAILY_URL))
    return nullcontext(response)


def test_conversion_nominal_holiday_cache_and_local_currency(client, monkeypatch):
    _, owner = new_user(client, "rates")
    org = new_organization(client, owner, "company")
    dataset = upload(client, org, owner, (
        b"date,amount,currency\n2025-03-08,-200,JPY\n2025-03-08,100,JPY\n"
        b"2025-03-08,5,RUB\n2025-03-08,5,\n,5,JPY\n2025-03-08,5,AAA\n"
    ))
    base = org + f"/datasets/{dataset['id']}/transactions"
    rows = client.get(base, headers=owner).json()["items"]

    def convert(index):
        return client.get(base + f"/{rows[index]['id']}/conversion", headers=owner)

    source = Mock(return_value=reply(XML))
    monkeypatch.setattr(httpx, "stream", source)
    assert convert(3).status_code == 422 and convert(4).status_code == 422
    assert convert(2).json()["amount_rub"] == "5.00"
    source.assert_not_called()
    actual = convert(0).json()
    assert actual["rate_date"] == "2025-03-07" and actual["requested_date"] == "2025-03-08"
    assert actual["amount_rub"] == "-119.70" and actual["nominal"] == 100
    assert convert(1).json()["amount_rub"] == "59.85"
    source.assert_called_once()
    assert source.call_args.kwargs["params"] == {"date_req": "08/03/2025"}
    assert convert(5).status_code == 422


def test_unavailable_source_can_be_retried(client, monkeypatch):
    _, owner = new_user(client, "rates")
    org = new_organization(client, owner, "company")
    dataset = upload(client, org, owner, b"date,amount,currency\n2025-03-08,1.10,USD\n")
    base = org + f"/datasets/{dataset['id']}/transactions"
    row = client.get(base, headers=owner).json()["items"][0]
    path = base + f"/{row['id']}/conversion"
    source = Mock(side_effect=[
        httpx.TimeoutException("timeout"), reply(b"<broken>"), reply(b"a" * 530000),
        reply(XML.replace(b">1<", b">0<")), httpx.ConnectTimeout("timeout"), reply(XML),
    ])
    monkeypatch.setattr(httpx, "stream", source)
    for _ in range(4):
        assert client.get(path, headers=owner).status_code == 503
    assert client.get(path, headers=owner).json()["amount_rub"] == "97.41"
    assert source.call_args.args[1] == currency_rates.ALTERNATE_URL
