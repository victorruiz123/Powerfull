"""Exports with one row per meter and time (time, meter, value) become one column per meter."""
from __future__ import annotations

import re
from dataclasses import replace

import pandas as pd

from . import columns, tables

MAX_METERS = 60
_METER_NAME = r"mätar|mätpunkt|meter|anläggning|maskin|machine|device|\bid\b|namn|name|objekt|kanal|channel|point|serie|\btag\b"
_CLOCK = r"^\s*\d{1,2}[:.]\d{2}"


def pivot(table: tables.Table) -> tuple[tables.Table, str | None]:
    """The table unchanged, or the same readings with each meter in a column of its own."""
    rows = table.rows
    stamped = [c for c in table.names if rows[c].str.match(tables.STAMP).mean() >= 0.9]
    if not stamped:
        return table, None
    clocks = [c for c in table.names if c not in stamped and rows[c].str.match(_CLOCK).mean() >= 0.9]
    keys = [stamped[0], *clocks[:1]]
    if rows.duplicated(subset=keys).mean() < 0.4:  # most times appear once: an ordinary table
        return table, None
    others = [c for c in table.names if c not in keys and c not in stamped]

    meter = None
    for name in sorted(others, key=lambda c: not re.search(_METER_NAME, c.lower())):
        values = rows[name]
        if not 2 <= values.nunique() <= MAX_METERS or (values == "").mean() > 0.01:
            continue
        is_text = tables.numbers(values, table.comma_separated).notna().mean() < 0.5
        if not (is_text or re.search(_METER_NAME, name.lower())):
            continue
        if rows.duplicated(subset=[*keys, name]).mean() <= 0.01:  # one reading per meter and time
            meter = name
            break
    if meter is None:
        return table, None

    values, unit_column = [], None
    for name in others:
        if name == meter:
            continue
        filled = rows[name][rows[name] != ""]
        if filled.empty:
            continue
        if filled.drop_duplicates().map(columns.unit_of).notna().all():
            unit_column = name
        elif tables.numbers(filled, table.comma_separated).notna().mean() >= 0.8:
            if columns.excluded_by_name(name, columns.unit_of(name)) is None:
                values.append(name)
    if not values:
        return table, None

    moment = rows[keys[0]] if len(keys) == 1 else rows[keys[0]].str.cat(rows[keys[1]], sep="\x1f")
    first = ~moment.duplicated()  # the times in the order the file has them
    times = pd.Index(moment[first])
    meters = list(dict.fromkeys(rows[meter]))
    if len(meters) * len(values) + len(keys) > tables.MAX_COLUMNS:
        return table, None
    wide = {key: rows.loc[first, key].tolist() for key in keys}
    for label in meters:
        mine = (rows[meter] == label) & ~rows.duplicated(subset=[*keys, meter])
        own = rows[mine].set_index(pd.Index(moment[mine])).reindex(times)
        for value in values:
            title = str(label)[:60]
            if len(values) > 1:
                title += f" – {value}"
            unit = columns.unit_of(value)
            if unit is None and unit_column:
                written = own[unit_column].dropna()
                written = written[written != ""]
                unit = columns.unit_of(written.iloc[0]) if len(written) else None
            if unit and not columns.unit_of(title):
                title += f" ({unit})"
            while title in wide:
                title += " (2)"
            wide[title] = own[value].fillna("").tolist()

    frame = pd.DataFrame(wide, dtype=str)
    note = (
        f"The file has one row per meter and time. The {len(meters)} meters in the column “{meter}” "
        "have each been put in their own column."
    )
    changed = replace(table, names=list(frame.columns), unit_row=[""] * frame.shape[1], rows=frame)
    return changed, note
