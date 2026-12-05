"""Read a table (CSV, Excel, JSON, XML, Parquet ...) into text cells, and find where it starts."""
from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

import pandas as pd

MAX_BYTES = 200 * 1024 * 1024
MAX_ROWS = 600_000  # a year of one-minute values
MAX_COLUMNS = 200
SPREADSHEETS = (".xlsx", ".xlsm", ".xls", ".ods")
EXTENSIONS = (".csv", ".tsv", ".txt", *SPREADSHEETS, ".parquet", ".json", ".xml")

# The compact yyyymmdd form is limited to real dates, so that meter ids are not read as dates.
DATE = (
    r"(\d{4}-\d{2}-\d{2}|\d{4}/\d{2}/\d{2}|\d{1,2}[./-]\d{1,2}[./-](?:\d{4}|\d{2})(?!\d)"
    r"|20\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])(?!\d))"
)
# groups: date, clock, am/pm, time zone offset
STAMP = re.compile(
    rf"^\s*{DATE}(?:(?:[ T_]|, )*(?:kl\.?\s*)?(\d{{1,2}}[:.]\d{{2}})(?:[:.]\d{{2}}(?:\.\d+)?)?(?:\s*([AaPp])\.?[Mm]\.?)?)?"
    r"\s*(Z|\+\d{2}:?\d{2})?"
)
_UNIT_CELL = re.compile(
    r"^[(\[]?\s*(kwh|mwh|wh|kw|mw|w|kvarh|kvar|kvah|kva|kwh/h|%|°c|c|a|v|hz|sek|kr|tco2|co2|ppm|s|h|min|-)\s*[)\]]?$",
    re.IGNORECASE,
)


class DataError(ValueError):
    """A problem with the uploaded file, described for the person who uploaded it."""


@dataclass
class Table:
    names: list[str]
    unit_row: list[str]  # unit written on a row of its own under the header, or ""
    rows: pd.DataFrame  # text cells, columns = names
    preamble: list[str]  # lines above the header
    comma_separated: bool  # then "1,234" is more likely a thousand than a decimal
    sheet: str | None
    sheets: list[str]  # Excel sheets that contain dated rows


def _cell(value) -> str:
    if value is None or (pd.api.types.is_scalar(value) and pd.isna(value)):
        return ""
    if isinstance(value, datetime):  # Excel stores times as fractions: round to the nearest minute
        return (value + timedelta(seconds=30)).strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, float):
        return repr(value)
    return str(value).strip()


def _dated_rows(rows: list[list[str]], limit: int = 200) -> int:
    return sum(any(STAMP.match(c) for c in row) for row in rows[:limit])


def _excel(content: bytes, sheet: str | None) -> tuple[list[list[str]], str | None, list[str]]:
    try:  # pandas recognises .xlsx, the old .xls and .ods from the content
        book = pd.read_excel(io.BytesIO(content), sheet_name=None, header=None, dtype=object, nrows=MAX_ROWS + 1)
    except Exception as error:  # the readers raise many different types
        raise DataError("The Excel file could not be read. Try saving it as CSV.") from error
    dated: dict[str, int] = {}
    for name, table in book.items():
        head = [[_cell(v) for v in row] for row in table.head(200).itertuples(index=False, name=None)]
        dated[name] = _dated_rows(head)
    chosen = sheet if sheet in book else max(dated, key=dated.get, default=None)
    if chosen is None:
        raise DataError("The Excel file seems to be empty.")
    rows = [[_cell(v) for v in row] for row in book[chosen].itertuples(index=False, name=None)]
    return rows, str(chosen), [str(name) for name, count in dated.items() if count >= 4]


def decode(content: bytes) -> str:
    if content[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return content.decode("utf-16", errors="replace")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")  # common in Swedish Windows exports


def _text(content: bytes) -> tuple[list[list[str]], bool]:
    text = decode(content)
    if "\x00" in text:
        raise DataError("The file does not look like a text file. Upload CSV or Excel (.xlsx).")
    sample = text.splitlines()[:50]
    counts = {d: sum(line.count(d) for line in sample) for d in (";", "\t", "|", ",")}
    # A semicolon, tab or bar beats a comma, which is usually the decimal sign in Swedish files.
    delimiter = next((d for d in (";", "\t", "|") if counts[d] >= len(sample) // 2 and counts[d] > 0), ",")
    rows = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    return rows, delimiter == ","


# --- JSON, XML, Parquet -----------------------------------------------------------

def _flatten(record: dict, prefix: str = "") -> dict:
    out: dict = {}
    for key, value in record.items():
        if isinstance(value, dict):
            out.update(_flatten(value, f"{prefix}{key}."))
        elif not isinstance(value, list):
            out[f"{prefix}{key}"] = value
    return out


def _record_list(node, depth: int = 0) -> list[dict]:
    """The longest list of records anywhere in the document, in any of the usual shapes."""
    found: list[dict] = []
    if depth > 5:
        return found
    if isinstance(node, list):
        records = [item for item in node if isinstance(item, dict)]
        if len(records) >= 0.9 * len(node):
            found = records
        for item in node[:50]:
            inner = _record_list(item, depth + 1)
            found = inner if len(inner) > len(found) else found
    elif isinstance(node, dict):
        lists = {k: v for k, v in node.items() if isinstance(v, list) and v and not isinstance(v[0], (dict, list))}
        lengths = {len(v) for v in lists.values()}
        if len(lists) >= 2 and len(lengths) == 1:  # one list per column
            found = [dict(zip(lists, row)) for row in zip(*lists.values())]
        stamped = [k for k in node if STAMP.match(str(k))]
        if len(stamped) >= 4 and len(stamped) >= 0.9 * len(node):  # {"2025-01-01 00:00": 12.5, ...}
            found = [{"time": k, "value": node[k]} for k in stamped]
        for value in node.values():
            inner = _record_list(value, depth + 1)
            found = inner if len(inner) > len(found) else found
    return found


def _records_to_rows(records: list[dict]) -> list[list[str]]:
    records = records[: MAX_ROWS + 1]
    keys: dict[str, None] = {}
    for record in records:
        keys.update(dict.fromkeys(record))
    names = list(keys)[: MAX_COLUMNS + 1]
    return [names, *([_cell(record.get(name)) for name in names] for record in records)]


def _json(content: bytes) -> list[list[str]]:
    try:
        document = json.loads(decode(content))
    except (ValueError, RecursionError) as error:
        raise DataError("The JSON file could not be read.") from error
    if isinstance(document, list) and document and all(isinstance(row, list) for row in document[:20]):
        return [[_cell(v) for v in row] for row in document[: MAX_ROWS + 1]]
    records = _record_list(document)
    if not records:
        raise DataError("Found no table in the JSON file.")
    # settings written once, such as "unit": "kWh", belong above the table
    preamble = []
    if isinstance(document, dict):
        preamble = [[f"{k}: {v}"] for k, v in _flatten(document).items() if isinstance(v, (str, int, float))][:20]
    return preamble + _records_to_rows([_flatten(record) for record in records])


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _xml(content: bytes) -> list[list[str]]:
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise DataError("The XML file could not be read.") from error
    best: list = []
    for parent in root.iter():
        groups: dict[str, list] = {}
        for child in parent:
            groups.setdefault(child.tag, []).append(child)
        for group in groups.values():
            best = group if len(group) > len(best) else best
    records = []
    for element in best[: MAX_ROWS + 1]:
        record = {_local(k): v for k, v in element.attrib.items()}
        for child in element.iter():
            if child is element:
                continue
            record.update({f"{_local(child.tag)}.{_local(k)}": v for k, v in child.attrib.items()})
            if child.text and child.text.strip():
                record[_local(child.tag)] = child.text.strip()
        if element.text and element.text.strip():
            record["value"] = element.text.strip()
        records.append(record)
    if len(records) < 2:
        raise DataError("Found no table in the XML file.")
    return _records_to_rows(records)


def _parquet(content: bytes) -> list[list[str]]:
    try:
        frame = pd.read_parquet(io.BytesIO(content))
    except Exception as error:  # pyarrow raises many different types
        raise DataError("The Parquet file could not be read.") from error
    if isinstance(frame.index, pd.DatetimeIndex) or frame.index.name:
        frame = frame.reset_index()
    frame = frame.head(MAX_ROWS + 1)
    return [[str(c) for c in frame.columns], *([_cell(v) for v in row] for row in frame.itertuples(index=False, name=None))]


def read(content: bytes, filename: str, sheet: str | None = None) -> Table:
    if len(content) > MAX_BYTES:
        raise DataError("The file is larger than 200 MB.")
    name = filename.lower()
    sheet_name, sheets, comma = None, [], False
    if name.endswith(SPREADSHEETS):
        rows, sheet_name, sheets = _excel(content, sheet)
    elif name.endswith(".json"):
        rows = _json(content)
    elif name.endswith(".xml"):
        rows = _xml(content)
    elif name.endswith(".parquet"):
        rows = _parquet(content)
    else:
        rows, comma = _text(content)
    rows = [row for row in rows if any(row)]
    if len(rows) < 2:
        raise DataError("The file seems to be empty.")
    if len(rows) > MAX_ROWS:
        raise DataError("The file has too many rows. Upload at most about one year of minute values per file.")

    # The table starts at the first of several dated rows in a row, so that a
    # "Period: 2025-01-01" line above the table is skipped.
    dated = [any(STAMP.match(c) for c in row) for row in rows[:110]]
    start = next((i for i in range(min(len(dated), 100)) if dated[i] and all(dated[i:i + 4])), None)
    if start is None:
        raise DataError("Found no column with date and time. The first column should look like 2025-01-31 14:00.")

    body = rows[start:]
    width = max(len(row) for row in body[:200])
    if width > MAX_COLUMNS:
        raise DataError(f"The file has more than {MAX_COLUMNS} columns.")
    body = [(row + [""] * width)[:width] for row in body]

    header, unit_row, header_at = [""] * width, [""] * width, start - 1
    if start:
        above = (rows[start - 1] + [""] * width)[:width]
        filled = [c for c in above if c]
        units_only = filled and sum(bool(_UNIT_CELL.match(c)) for c in filled) >= 0.6 * len(filled)
        if units_only and start >= 2 and sum(bool(c) for c in rows[start - 2]) >= 2:
            unit_row = [c.strip("()[] ") if _UNIT_CELL.match(c) else "" for c in above]
            header_at = start - 2
        header = (rows[header_at] + [""] * width)[:width]

    names: list[str] = []
    for i in range(width):
        column = header[i][:80] or f"Column {i + 1}"
        while column in names:
            column += " (2)"
        names.append(column)

    return Table(
        names=names,
        unit_row=unit_row,
        rows=pd.DataFrame(body, columns=names, dtype=str),
        preamble=[" ".join(c for c in row if c) for row in rows[:max(header_at, 0)]][:30],
        comma_separated=comma,
        sheet=sheet_name,
        sheets=sheets,
    )


def numbers(texts: pd.Series, comma_separated: bool) -> pd.Series:
    """Text cells to numbers. The decimal sign is decided once for the whole column."""
    s = texts.str.replace(r"[\s  ']", "", regex=True).str.replace("−", "-", regex=False)
    both = s.str.contains(",", regex=False) & s.str.contains(".", regex=False)
    european = english = both
    if both.any():  # the sign that comes last is the decimal sign
        european = both & (s.str.rfind(",") > s.str.rfind("."))
        english = both & ~european
        s = s.mask(european, s.str.replace(".", "", regex=False))
        s = s.mask(english, s.str.replace(",", "", regex=False))
    has_comma = s.str.contains(",", regex=False)
    if has_comma.any():
        plain = has_comma & ~european
        grouped = plain.any() and s[plain].str.fullmatch(r"-?\d{1,3}(,\d{3})+").all()
        thousands = grouped and not european.any() and (english.any() or comma_separated)
        s = s.str.replace(",", "" if thousands else ".", regex=False)
    if s.str.fullmatch(r"-?\d{1,3}(\.\d{3}){2,}").any():  # 1.234.567
        s = s.str.replace(".", "", regex=False)
    values = pd.to_numeric(s.where(s != "", None), errors="coerce").astype(float)
    return values.where(values.abs() < 1e12)
