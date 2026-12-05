"""Turn one electricity export (any table format) into power in kW over time.

1. tables.py reads the file and finds the header; longformat.py spreads meters into columns.
2. timeline.py reads the timestamps and the interval.
3. columns.py works out what each column is, and which one is the consumption.
4. quality.py checks the result.

Whatever cannot be settled from the file becomes a question. The user confirms the
interpretation before anything is analysed, and every figure is calculated here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from . import columns, longformat, quality, tables, timeline
from .tables import MAX_BYTES, DataError

__all__ = ["MAX_BYTES", "UNITS", "DataError", "Imported", "load"]

UNITS = columns.UNITS
MAPPING_KEYS = ("sheet", "time_column", "total_column", "unit", "machines", "label", "date_order")
PREVIEW_ROWS = 6
_MINUTES = "__minutes"


@dataclass
class Imported:
    kw: pd.DataFrame  # index: start of each period (local time); mean kW; the total column first
    minutes: pd.Series  # length of each period, same index as kw
    total_column: str | None
    unit: str | None  # unit of the total column in the file
    interval_minutes: int
    mapping: dict  # the interpretation used, whether detected or chosen by the user
    column_info: list[dict]
    questions: list[str] = field(default_factory=list)  # must be answered before analysis
    checks: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # how the file was read
    preview: list[dict] = field(default_factory=list)
    time_columns: list[str] = field(default_factory=list)
    sheets: list[str] = field(default_factory=list)
    label_why: str = ""
    preamble: list[str] = field(default_factory=list)  # lines above the table
    unreadable_times: int = 0
    identical_duplicates: int = 0
    conflicting_duplicates: int = 0

    @property
    def ready(self) -> bool:
        """True when the data may be analysed (once the user has confirmed it)."""
        return (
            self.total_column is not None and self.unit is not None and not self.questions
            and not any(c["level"] == "error" for c in self.checks)
        )

    @property
    def columns(self) -> list[str]:
        return list(self.kw.columns)


def _preamble_unit(preamble: list[str]) -> str | None:
    """A line such as "Enhet: kWh" above the table."""
    found = {columns.unit_of(line) for line in preamble if re.search(r"enhet|unit", line, re.IGNORECASE)} - {None}
    return found.pop() if len(found) == 1 else None


def _classify(table: tables.Table, time: timeline.Timeline) -> tuple[list[dict], dict[str, pd.Series]]:
    """Say what every column is, and keep the numbers of those that could be consumption."""
    reference = time.start.dt.normalize() + time.clock
    order = time.start.dropna().sort_values(kind="stable").index
    info: list[dict] = []
    numeric: dict[str, pd.Series] = {}
    for position, name in enumerate(table.names):
        cells = table.rows[name]
        unit = columns.unit_of(name) or columns.unit_of(table.unit_row[position])
        entry = {
            "name": name, "role": "unused", "reason": "", "unit": unit, "selectable": False,
            "category": None, "sample": [v for v in cells.head(40) if v][:3], "range": None,
        }
        info.append(entry)
        if name == time.time_column:
            entry.update(role="time", reason="Date and time")
            continue
        if name == time.clock_column:
            entry.update(role="clock", reason="Time of day")
            continue

        filled = cells != ""
        values = tables.numbers(cells, table.comma_separated)
        named = columns.excluded_by_name(name, unit)
        if filled.mean() < 0.2 or values[filled].notna().mean() < 0.8:
            reason = "Empty column" if filled.mean() < 0.2 else "Text, not numbers"
            entry.update(role="text", reason=f"Left out: {named[1]}" if named else reason)
            continue
        entry["range"] = [float(values.min()), float(values.max())]
        valued = columns.excluded_by_values(values.loc[order], reference.loc[order], unit)
        if values.nunique() <= 1 and not columns.score(name, unit):
            valued = valued or ("constant", "the same value on every row")
        found = named
        if valued and (named is None or (valued[0] in columns.HARD and named[0] not in columns.HARD)):
            found = valued
        if found:
            entry.update(role="excluded", category=found[0], reason=f"Left out: {found[1]}",
                         selectable=found[0] not in columns.HARD)
            if found[0] not in columns.HARD:
                numeric[name] = values  # the user may overrule this
        else:
            entry["selectable"] = True
            numeric[name] = values
    return info, numeric


def load(content: bytes, filename: str, mapping: dict | None = None, min_days: int = quality.MIN_DAYS) -> Imported:
    """Interpret a file. `mapping` holds the user's corrections; anything left out is detected.

    `min_days` is 0 for a file that may be one part of a longer series.
    """
    wanted = {k: v for k, v in (mapping or {}).items() if k in MAPPING_KEYS and v is not None}
    for key, allowed in (("unit", UNITS), ("label", ("start", "end")), ("date_order", ("dmy", "mdy"))):
        if key in wanted and wanted[key] not in allowed:
            raise DataError(f"Unknown value for {key}: {wanted[key]}")

    table = tables.read(content, filename, wanted.get("sheet"))
    table, pivot_note = longformat.pivot(table)
    time = timeline.read(table.rows, wanted.get("time_column"), wanted.get("label"), wanted.get("date_order"))
    if min_days and time.start.max() - time.start.min() < pd.Timedelta(days=min_days - 1):
        raise DataError(f"At least {min_days} days of hourly or 15-minute readings are needed. Ideally 12 months.")
    info, numeric = _classify(table, time)
    by_name = {entry["name"]: entry for entry in info}

    # --- which column is the consumption? -------------------------------------------
    candidates = [n for n in numeric if by_name[n]["role"] != "excluded"]
    if not candidates and not wanted.get("total_column"):
        raise DataError("Found no column with electricity use in numbers.")

    def usable(name: str) -> str:
        if name not in by_name:
            raise DataError(f"The column '{name}' is not in the file.")
        if name not in numeric:
            raise DataError(f"The column '{name}' cannot be used as consumption. {by_name[name]['reason']}.")
        return name

    questions: list[str] = []
    notes = [pivot_note, *time.notes] if pivot_note else list(time.notes)
    total = wanted.get("total_column")
    if total is not None:
        usable(total)
    else:
        total = columns.choose_total({n: columns.score(n, by_name[n]["unit"]) for n in candidates})
        if total is None:
            questions.append("We cannot tell which column is the use of the whole site. Choose it.")

    unit = wanted.get("unit")
    if total is not None:
        written = by_name[total]["unit"]
        if unit is None:
            unit = written or _preamble_unit(table.preamble)
        if unit is None:
            questions.append("The file does not say which unit the numbers are in. Choose the unit.")
        elif written and unit != written:
            notes.append(f"The column says {written} but you have chosen {unit}.")
        if by_name[total]["role"] == "excluded":
            notes.append(f"You have chosen a column we would otherwise have left out. {by_name[total]['reason']}.")

    if "machines" in wanted:
        machines = [usable(n) for n in wanted["machines"] if n != total]
    else:
        # only meters with a stated unit, and never a second "total"
        machines = [n for n in candidates if n != total and by_name[n]["unit"] and not columns.is_total_name(n)] if total else []

    if time.date_order_open and "date_order" not in wanted:
        questions.append("The dates can be read both as day/month and as month/day. Choose which.")

    # --- build the series -------------------------------------------------------------
    frame = pd.DataFrame(index=table.rows.index)
    if total is not None and unit is not None:
        for name in [total, *machines]:
            own = unit if name == total else (by_name[name]["unit"] or unit)
            frame[name] = columns.to_kw(numeric[name], own, time.minutes)

    for entry in info:
        if entry["name"] == total:
            entry.update(role="total", reason="Total consumption")
        elif entry["name"] in machines:
            entry.update(role="machine", reason="Its own meter (a machine or part of the site)")
        elif entry["role"] == "unused":
            entry["reason"] = "Not used" if entry["unit"] else "Not used: the name has no unit"

    preview = []
    for row in table.rows.index[:PREVIEW_ROWS]:
        start = time.start[row]
        written = table.rows.at[row, time.time_column]
        if time.clock_column:
            written += f" {table.rows.at[row, time.clock_column]}"
        preview.append({
            "written": written,
            "start": None if pd.isna(start) else start.isoformat(),
            "minutes": int(time.minutes[row]),
            "value": table.rows.at[row, total] if total else None,
            "kw": float(frame.at[row, total]) if total in frame.columns and pd.notna(frame.at[row, total]) else None,
        })

    frame[_MINUTES] = time.minutes
    frame.index = pd.DatetimeIndex(time.start)
    readable = frame.index.notna()
    unreadable = int((~readable).sum())
    frame = frame[readable].sort_index(kind="stable")

    checks: list[dict] = []
    duplicates = (0, 0)
    if total in frame.columns:
        # the repeated hour when the clocks go back is two real hours, not a duplicate
        identical = frame.reset_index().duplicated().to_numpy() & ~quality.clock_change(frame.index, 10)
        frame = frame[~identical]
        repeated = frame.index.duplicated() & ~quality.clock_change(frame.index, 10)
        conflicting = int(repeated.sum())
        if conflicting:  # keep the highest reading for each time
            ranked = frame.sort_values(total, kind="stable", na_position="first")
            drop = ranked.index.duplicated(keep="last") & ~quality.clock_change(ranked.index, 10)
            frame = ranked[~drop].sort_index(kind="stable")
        duplicates = (int(identical.sum()), conflicting)
        checks = quality.check(
            frame.drop(columns=_MINUTES), frame[_MINUTES], total, unreadable_times=unreadable,
            identical_duplicates=int(identical.sum()), conflicting_duplicates=conflicting,
        )

    return Imported(
        kw=frame.drop(columns=_MINUTES),
        minutes=frame[_MINUTES],
        total_column=total,
        unit=unit,
        interval_minutes=time.interval_minutes,
        mapping={
            "sheet": table.sheet, "time_column": time.time_column, "total_column": total, "unit": unit,
            "machines": machines, "label": time.label, "date_order": time.date_order,
        },
        column_info=info,
        questions=questions,
        checks=checks,
        notes=notes,
        preview=preview,
        time_columns=time.time_columns,
        sheets=table.sheets,
        label_why=time.label_why,
        preamble=table.preamble,
        unreadable_times=unreadable,
        identical_duplicates=duplicates[0],
        conflicting_duplicates=duplicates[1],
    )
