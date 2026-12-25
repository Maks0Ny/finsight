from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from backend.app.processing.csv_import import read_transactions
from backend.app.processing.xml_import import InvalidXML, read_xml_transactions

ZONE = ZoneInfo("Europe/Moscow")


def test_samples_have_the_same_transactions():
    public = Path(__file__).resolve().parents[4] / "frontend/public"
    csv = list(read_transactions(public / "finsight-example.csv", ZONE))
    xml = list(read_xml_transactions(public / "finsight-example.xml", ZONE))
    assert len(xml) == len(csv) == 53
    assert [row for _, row, _ in xml] == [row for _, row, _ in csv]
    assert xml[0][0] == 1 and csv[0][0] == 2


def test_xml_fields_sharing_line_and_invalid_records(tmp_path):
    path = tmp_path / "input.xml"
    path.write_text(
        "<transactions><transaction><amt>-10,51</amt><merchant>  А &amp; Б  </merchant>"
        "<is_fraud>1</is_fraud></transaction><transaction/><transaction><amount>1</amount>"
        "<currency>usd</currency></transaction></transactions>", encoding="utf-8-sig",
    )
    first, bad, last = read_xml_transactions(path, ZONE)
    assert first[1]["description"] == "А & Б"
    assert first[1]["amount"] == Decimal("-10.51") and first[1]["source_label"] == 1
    assert bad[0] == 2 and bad[1] is None and "сумм" in bad[2]
    assert last[0] == 3 and last[1]["currency"] == "USD"


@pytest.mark.parametrize("content", [
    b"<!DOCTYPE transactions><transactions/>",
    b"<other/>",
    b"<transactions>unexpected text</transactions>",
    b"<transactions><transaction amount='10'/></transactions>",
    b"<transactions><transaction><amount>1</amount><amt>2</amt></transaction></transactions>",
    b"<transactions><transaction><description>" + b"a" * 4097,
    b"<transactions><transaction></transactions>",
    b"<transactions>\xff</transactions>",
    b"<transactions>\x00</transactions>",
])
def test_bad_structure_rejects_whole_xml(tmp_path, content):
    path = tmp_path / "input.xml"
    path.write_bytes(content)
    with pytest.raises(InvalidXML):
        list(read_xml_transactions(path, ZONE))
