"""Потоковый импорт transactions → transaction → поля одной операции."""

from pathlib import Path
from xml.etree.ElementTree import ParseError, XMLParser
from zoneinfo import ZoneInfo

from .csv_import import COLUMN_NAMES, parse_transaction


class InvalidXML(ValueError):
    """Ошибка структуры документа. Отменяет импорт всего файла."""


# Названия полей совпадают с заголовками CSV. Например, amt и amount — одно поле.
FIELDS = {name: field for field, names in COLUMN_NAMES.items() for name in names}


class TransactionReader:
    """XMLParser вызывает методы при открытии тега, чтении текста и закрытии тега."""

    def __init__(self):
        self.depth = 0
        self.values = {}
        self.rows = []
        self.field = None

    def doctype(self, name, public_id, system_id):
        # Для выписки не нужны ни DTD, ни определения пользовательских сущностей.
        raise InvalidXML("Объявления DOCTYPE в выписке запрещены.")

    def start(self, tag, attributes):
        self.depth += 1
        if attributes:
            raise InvalidXML("Значения XML указывайте внутри тегов без атрибутов.")
        if self.depth == 1 and tag == "transactions":
            return
        if self.depth == 2 and tag == "transaction":
            self.values = {}
            return
        if self.depth != 3 or tag.lower() not in FIELDS:
            raise InvalidXML("Проверьте структуру XML. Ожидаются transactions, transaction и поля операции.")
        self.field = FIELDS[tag.lower()]
        if self.field in self.values:
            raise InvalidXML("В одной операции XML поле встречается дважды.")
        self.values[self.field] = ""

    def data(self, text):
        if self.field is None:
            if text.strip():
                raise InvalidXML("Текст XML должен находиться внутри поля операции.")
            return
        # Парсер может разбить одно поле на несколько вызовов data.
        self.values[self.field] += text
        if len(self.values[self.field]) > 4096:
            raise InvalidXML("Слишком длинное поле XML.")

    def end(self, tag):
        if self.depth == 3:
            self.values[self.field] = self.values[self.field].strip()
            self.field = None
        elif self.depth == 2:
            self.rows.append(self.values)
        self.depth -= 1


def read_xml_transactions(path: Path, zone: ZoneInfo, metadata: dict | None = None):
    # Держим в памяти один блок и текущую операцию. Номер означает порядковый
    # номер transaction с 1 и не зависит от отступов и переносов строк XML.
    reader = TransactionReader()
    parser = XMLParser(target=reader, encoding="utf-8")
    if metadata is not None:
        metadata["adapter_name"] = "xml_transactions"
    number = 0
    try:
        with path.open(encoding="utf-8-sig") as source:
            while block := source.read(64 * 1024):
                if "\x00" in block:
                    raise InvalidXML("Сохраните XML в кодировке UTF-8.")
                parser.feed(block)
                for values in reader.rows:
                    number += 1
                    try:
                        row = parse_transaction(values, zone)
                    except ValueError as exc:
                        yield number, None, str(exc)
                    else:
                        yield number, row, ""
                reader.rows.clear()
            parser.close()
    except UnicodeDecodeError as exc:
        raise InvalidXML("Сохраните XML в кодировке UTF-8.") from exc
    except ParseError as exc:
        raise InvalidXML(f"Неверный XML, строка {exc.position[0]}. Проверьте теги и спецсимволы.") from exc
