"""Курсы Банка России. В запрос к источнику уходит только календарная дата."""

import logging
import ssl
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from . import service
from .errors import InvalidDataError, RateUnavailableError
from .models import CurrencyRate
from .schemas import RateResponse

DAILY_URL = "https://cbr.ru/scripts/XML_daily.asp"
ALTERNATE_URL = "https://www.cbr.ru/scripts/XML_daily.asp"
logger = logging.getLogger(__name__)


def fetch_daily_rates(day: date, url: str = DAILY_URL) -> bytes:
    # Ограничиваем и время ожидания, и объём распакованного XML.
    body = bytearray()
    with httpx.stream(
        "GET", url, params={"date_req": day.strftime("%d/%m/%Y")},
        timeout=httpx.Timeout(6, connect=4), verify=ssl.create_default_context(),
    ) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes(chunk_size=16384):
            body.extend(chunk)
            if len(body) > 512 * 1024:
                raise ValueError("Слишком большой XML")
    return bytes(body)


def parse_rate(xml: bytes, currency: str, day: date):
    if b"<!DOCTYPE" in xml.upper() or b"\x00" in xml:
        raise ValueError("Недопустимый формат XML")
    root = ElementTree.fromstring(xml)
    effective = datetime.strptime(root.get("Date", ""), "%d.%m.%Y").date()
    if root.tag != "ValCurs" or effective > day or root.find("Valute") is None:
        raise ValueError("Неверная дата или формат источника")
    for item in root.findall("Valute"):
        if item.findtext("CharCode") == currency:
            nominal = int(item.findtext("Nominal") or "0")
            value = Decimal((item.findtext("Value") or "0").replace(",", "."))
            if not (0 < nominal <= 1_000_000 and value.is_finite() and 0 < value < 10**12
                    and value.as_tuple().exponent >= -6):
                raise ValueError("Некорректный номинал или курс")
            return effective, nominal, value
    raise InvalidDataError("По этой валюте на выбранную дату нет курса Банка России.")


def get_daily_rate(session: Session, currency: str, day: date) -> CurrencyRate:
    if currency == "RUB":
        return CurrencyRate(currency="RUB", requested_date=day, rate_date=day, nominal=1, rubles=Decimal(1))
    if day > datetime.now(ZoneInfo("Europe/Moscow")).date() or day.year < 1992:
        raise InvalidDataError("Курс на эту дату недоступен.")
    saved = session.get(CurrencyRate, (currency, day))
    if saved:
        return saved
    try:
        try:
            xml = fetch_daily_rates(day)
        except httpx.ConnectTimeout:
            # При тайм-ауте подключения однократно пробуем второй адрес того же сервиса.
            xml = fetch_daily_rates(day, ALTERNATE_URL)
        effective, nominal, value = parse_rate(xml, currency, day)
    except (httpx.HTTPError, ElementTree.ParseError, ValueError, InvalidOperation, LookupError) as exc:
        logger.warning("Не удалось получить курс Банка России (%s)", type(exc).__name__)
        raise RateUnavailableError() from exc
    session.execute(insert(CurrencyRate).values(
        currency=currency, requested_date=day, rate_date=effective, nominal=nominal, rubles=value,
    ).on_conflict_do_nothing())
    session.commit()
    return session.get(CurrencyRate, (currency, day))


def convert_transaction(session, dataset, row):
    if not row.currency or not row.transaction_time:
        raise InvalidDataError("Для пересчёта нужны дата и валюта операции.")
    day = row.transaction_time.astimezone(service.organization_zone(session, dataset)).date()
    rate = get_daily_rate(session, row.currency, day)
    with localcontext() as context:
        context.prec = 42
        amount = (row.amount * rate.rubles / rate.nominal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return RateResponse(
        requested_date=rate.requested_date, rate_date=rate.rate_date, nominal=rate.nominal,
        currency=row.currency, rubles=rate.rubles, amount_rub=amount,
    )
