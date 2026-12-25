from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from backend.app.processing.csv_import import InvalidCSV, parse_amount, read_transactions
from backend.app.processing.service import safe_cell


ZONE = ZoneInfo("Europe/Moscow")


def read_csv(tmp_path, text):
    path = tmp_path / "input.csv"
    path.write_text(text, encoding="utf-8-sig")
    return list(read_transactions(path, ZONE))


@pytest.mark.parametrize("value, expected", [
    ("-1 200,01", "-1200.01"),
    ("+55.1234", "55.1234"),
    ("0", "0"),
    ("1\u00a0000\u00a0000,50", "1000000.50"),
    ("9999999999999999.9999", "9999999999999999.9999"),
])
def test_valid_amount(value, expected):
    assert parse_amount(value) == Decimal(expected)


@pytest.mark.parametrize("value", ["", "NaN", "inf", "1e10", "0.00001", "10000000000000000", "1 00", "10 ₽"])
def test_invalid_amount_is_not_replaced_by_zero(value):
    with pytest.raises(ValueError):
        parse_amount(value)


def test_kaggle_fields_and_privacy(tmp_path):
    result = read_csv(tmp_path, (
        ",trans_date_trans_time,cc_num,first,merchant,category,amt,trans_num,is_fraud\n"
        '0,2026-03-01 11:10:00,1234,User,"Books, gifts",shop,15.75,tx100,1\n'
    ))
    number, row, message = result[0]
    assert number == 2 and not message
    assert row["transaction_time"].utcoffset().total_seconds() == 3 * 3600
    assert row["source_transaction_id"] == "tx100"
    assert row["source_label"] == 1 and row["description"] == "Books, gifts"
    assert row["currency"] is None
    assert "cc_num" not in row and "first" not in row


def test_single_amount_column_with_decimal_comma(tmp_path):
    rows = read_csv(tmp_path, "Сумма\n-12,04\n3.61\n")
    assert [row["amount"] for _, row, _ in rows] == [Decimal("-12.04"), Decimal("3.61")]


def test_russian_headers_and_multiline_issues(tmp_path):
    rows = read_csv(tmp_path, (
        'Дата;Сумма;Валюта;Описание\n'
        '28.02.2026;5,45;rub;"Две\nстроки"\n'
        '29.02.2026;5;RUB;Неверная дата\n'
        '01.03.2026;1;₽;Неверная валюта\n'
        '01.03.2026;2;RUB\n'
    ))
    assert rows[0][1]["amount"] == Decimal("5.45")
    assert rows[0][1]["currency"] == "RUB"
    assert [number for number, row, message in rows if row is None and message] == [4, 5, 6]


@pytest.mark.parametrize("text", [
    "", "Amount,amount\n1,2\n", "date,unknown\n2026-01-01,a\n", 'amount,category\n1,"broken\n',
])
def test_structural_errors_are_reported(tmp_path, text):
    with pytest.raises(InvalidCSV):
        read_csv(tmp_path, text)


def test_blank_lines_and_invalid_fields_keep_source_numbers(tmp_path):
    rows = read_csv(tmp_path, (
        "date;amount;description\n\n"
        "02/03/2025;1;x\n"
        "9999-01-01;2;x\n"
        ";3;bad\x00text\n"
        ";4;" + "a" * 501 + "\n"
        ";5;ok\n"
    ))
    assert [number for number, row, error in rows if row is None and error] == [3, 4, 5, 6]
    assert rows[-1][0] == 7 and rows[-1][1]["amount"] == 5


@pytest.mark.parametrize("content, message", [
    (b"amount\n\xff", "UTF-8"),
    (b"amount;" + b"x" * 65530, "Заголовок"),
], ids=["not-utf8", "long-header"])
def test_bad_encoding_or_oversized_header_rejects_file(tmp_path, content, message):
    path = tmp_path / "input.csv"
    path.write_bytes(content)
    with pytest.raises(InvalidCSV, match=message):
        list(read_transactions(path, ZONE))


def test_tab_separated_mixed_dates_and_optional_label(tmp_path):
    result = read_csv(tmp_path, (
        "date\tamount\tis_fraud\n"
        "2026-01-01T22:00:00+00:00\t2\t0\n"
        "\t3\t\n"
        "\t4\t2\n"
    ))
    assert result[0][1]["transaction_time"].astimezone(ZONE).day == 2
    assert result[0][1]["source_label"] == 0
    assert result[1][1]["source_label"] is None
    assert result[2][1] is None


@pytest.mark.parametrize("value", ["=SUM(1)", "+123", "-42", "@name", "  =1", "\t1", "\n2"])
def test_formula_text_is_escaped_in_csv(value):
    assert safe_cell(value) == "'" + value
    assert safe_cell("Обычный текст") == "Обычный текст"
