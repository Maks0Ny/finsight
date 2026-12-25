import csv
import re
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo


# В БД переносим только эти столбцы. Например, номер карты из fraudTrain
# и персональные данные владельца не попадают в таблицу транзакций.
COLUMN_NAMES = {
    "amount": ("amount", "amt", "transaction_amount", "сумма", "сумма операции"),
    "transaction_time": (
        "transaction_time", "trans_date_trans_time", "transaction_date",
        "date", "datetime", "дата", "дата операции", "дата и время",
    ),
    "currency": ("currency", "currency_code", "валюта"),
    "category": ("category", "категория"),
    "description": (
        "description", "merchant", "counterparty", "описание", "контрагент", "назначение", "назначение платежа",
    ),
    "source_transaction_id": ("source_transaction_id", "transaction_id", "trans_num", "id", "номер операции"),
    "source_label": ("source_label", "is_fraud", "метка", "метка источника"),
}


class InvalidCSV(ValueError):
    """Ошибка структуры всего файла. Текст можно показать пользователю."""


def parse_header(header: list[str]) -> dict[str, int]:
    names = [name.strip().lower() for name in header]
    # В выгрузках pandas первый столбец часто содержит безымянный индекс.
    if not names or not any(names):
        raise InvalidCSV("В файле нет заголовка.")
    if len(set(names)) != len(names):
        raise InvalidCSV("Названия столбцов в CSV не должны повторяться.")
    columns = {}
    for field, variants in COLUMN_NAMES.items():
        for variant in variants:
            if variant in names:
                columns[field] = names.index(variant)
                break
    if "amount" not in columns:
        raise InvalidCSV("Нет столбца с суммой. Назовите его amount, amt или «Сумма».")
    return columns


def parse_amount(value: str) -> Decimal:
    # Не округляем длинные значения и не подменяем ошибочную сумму нулём.
    if not re.fullmatch(r"[+-]?(?:[0-9]+|[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3})+)(?:[.,][0-9]{1,4})?", value):
        raise ValueError("Неверная сумма. Допустимо до четырёх знаков после запятой.")
    amount = Decimal("".join(value.split()).replace(",", "."))
    if abs(amount) >= 10**16:
        raise ValueError("Слишком большая сумма.")
    return amount


def parse_time(value: str, zone: ZoneInfo) -> datetime | None:
    if not value:
        return None
    try:
        if re.match(r"^\d{2}\.\d{2}\.\d{4}", value):
            value = f"{value[6:10]}-{value[3:5]}-{value[:2]}{value[10:]}"
        if not re.match(r"^\d{4}-\d{2}-\d{2}(?:[T ]|$)", value):
            raise ValueError
        parsed = datetime.fromisoformat(value)
        if parsed.year in (1, 9999):
            raise ValueError
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=zone)
    except ValueError as exc:
        raise ValueError("Неверная дата. Используйте ГГГГ-ММ-ДД или ДД.ММ.ГГГГ.") from exc


def parse_transaction(values: dict[str, str], zone: ZoneInfo) -> dict:
    """Общие правила для одной операции из CSV или XML."""
    if "amount" not in values:
        raise ValueError("У операции нет суммы.")
    if any("\x00" in value for value in values.values()):
        raise ValueError("Недопустимый символ в строке.")

    currency = values.get("currency", "").upper()
    if currency and not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError("Код валюты должен состоять из трёх латинских букв.")

    label = values.get("source_label", "")
    if label not in ("", "0", "1"):
        raise ValueError("Метка источника должна быть равна 0 или 1.")

    for key, limit in (("category", 150), ("description", 500), ("source_transaction_id", 255)):
        if len(values.get(key, "")) > limit:
            raise ValueError("Слишком длинная категория, описание или идентификатор.")

    return {
        "amount": parse_amount(values["amount"]),
        "transaction_time": parse_time(values.get("transaction_time", ""), zone),
        "category": values.get("category") or None,
        "description": values.get("description") or None,
        "source_transaction_id": values.get("source_transaction_id") or None,
        "currency": currency or None,
        "source_label": int(label) if label else None,
    }


def adapter_name(header: list[str]) -> str:
    fields = {value.strip().lower() for value in header}
    if {"amt", "trans_num", "trans_date_trans_time", "is_fraud"} <= fields:
        return "fraud_transactions"
    if fields.intersection(COLUMN_NAMES["currency"]):
        return "currency_transactions"
    return "transactions"


def read_transactions(
    path: Path, zone: ZoneInfo, metadata: dict | None = None,
) -> Iterator[tuple[int, dict | None, str]]:
    """Читаем по одной записи. Номер указывает на первую физическую строку записи."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            first = source.readline(65_537)
            if len(first) > 65_536:
                raise InvalidCSV("Заголовок CSV слишком длинный.")
            # В файле из одной колонки запятая может быть десятичным знаком.
            delimiter = max((";", ",", "\t"), key=lambda char: len(next(csv.reader([first], delimiter=char))))
            source.seek(0)
            reader = csv.reader(source, delimiter=delimiter, strict=True)
            header = next(reader, [])
            columns = parse_header(header)
            if metadata is not None:
                metadata["adapter_name"] = adapter_name(header)
            while True:
                number = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                if not row:
                    continue
                if len(row) != len(header):
                    yield number, None, "Количество значений отличается от числа столбцов."
                    continue
                try:
                    values = {field: row[index].strip() for field, index in columns.items()}
                    parsed = parse_transaction(values, zone)
                except ValueError as exc:
                    yield number, None, str(exc)
                else:
                    yield number, parsed, ""
    except UnicodeDecodeError as exc:
        raise InvalidCSV("Сохраните CSV в кодировке UTF-8.") from exc
    except csv.Error as exc:
        raise InvalidCSV("Не удалось прочитать CSV. Проверьте разделители и кавычки.") from exc
