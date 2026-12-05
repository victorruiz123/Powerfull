"""When was each reading taken, and how long a period does it cover?

Three things differ between exports and change the result if guessed wrong: day/month
order, whether the time marks the start or the end of the period, and the interval.
Each is derived from the data where possible, and otherwise put to the user.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .tables import STAMP, DataError

LOCAL_TZ = "Europe/Stockholm"
_CLOCK = re.compile(r"^\s*(\d{1,2})[:.](\d{2})")
_START_WORDS = r"\bstart|\bfrån\b|\bfrom\b|\bbegin"
_END_WORDS = r"\bslut|\btill\b|\bend\b|\bstop|\bto\b|ending"
_VALID_INTERVALS = (1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30, 60)
_DAY = pd.Timedelta("1D")


@dataclass
class Timeline:
    time_column: str
    clock_column: str | None
    time_columns: list[str]  # all columns that could be the time column
    clock: pd.Series  # time of day exactly as written, per row (NaT where unreadable)
    start: pd.Series  # start of each row's period, local time
    minutes: pd.Series  # length of each row's period
    interval_minutes: int  # the most common length
    label: str  # does the written time mark the "start" or the "end" of the period?
    label_why: str
    date_order: str | None  # "dmy" or "mdy" for dates like 03/04/2025
    date_order_open: bool  # True when the file does not show which it is
    notes: list[str] = field(default_factory=list)


def _words(name: str) -> str:
    return " ".join(re.sub(r"[^0-9a-zåäö]+", " ", name.lower()).split())


def _pick_time_column(table: pd.DataFrame, wanted: str | None) -> tuple[str, list[str]]:
    candidates = [c for c in table.columns if table[c].str.match(STAMP).mean() >= 0.9]
    if not candidates:
        raise DataError("Found no column where nearly every row is a date and time.")
    if wanted in candidates:
        return wanted, candidates
    # With both a "from" and a "to" column, use the one that marks the start.
    ranked = sorted(candidates, key=lambda c: (bool(re.search(_END_WORDS, _words(c))), not re.search(_START_WORDS, _words(c))))
    return ranked[0], candidates


def _clock_column(table: pd.DataFrame, time_column: str) -> tuple[str | None, pd.Series | None, bool]:
    """Time of day kept in a column of its own. Returns (column, "HH:MM" values, numbered hours)."""
    for column in table.columns:
        if column == time_column:
            continue
        values = table[column]
        if values.str.match(_CLOCK).mean() >= 0.9:
            found = values.str.extract(_CLOCK)
            return column, found[0].str.cat(found[1], sep=":"), False
        if re.search(r"tim|hour", column.lower()) and values.str.fullmatch(r"\d{1,2}").mean() >= 0.9:
            hours = pd.to_numeric(values, errors="coerce")
            if hours.max() == 24:  # 1-24 numbering: hour 1 starts at 00:00
                hours = hours - 1
            return column, hours.map(lambda h: None if pd.isna(h) else f"{int(h)}:00"), True
    return None, None, False


def _compose(day: pd.Series, clock: pd.Series, ampm: pd.Series, order: str) -> pd.Series:
    """Dates (separators already "-") plus clock texts to timestamps."""
    parsed = pd.Series(pd.NaT, index=day.index, dtype="datetime64[ns]")
    short = "%d-%m" if order == "dmy" else "%m-%d"
    for pattern, layout in (
        (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
        (r"\d{8}", "%Y%m%d"),
        (r"\d{1,2}-\d{1,2}-\d{4}", f"{short}-%Y"),
        (r"\d{1,2}-\d{1,2}-\d{2}", f"{short}-%y"),
    ):
        match = day.str.fullmatch(pattern).fillna(False).astype(bool)
        if match.any():
            parsed[match] = pd.to_datetime(day[match], format=layout, errors="coerce")
    hhmm = clock.astype("string").str.replace(".", ":", regex=False).str.extract(r"(\d{1,2}):(\d{2})")
    hour, minute = (pd.to_numeric(hhmm[i], errors="coerce").astype(float) for i in (0, 1))
    half = ampm.fillna("").astype(str).str.lower()
    hour = hour.mask((half == "p") & (hour < 12), hour + 12).mask((half == "a") & (hour == 12), 0)
    if hour.isna().all():  # dates only: the interval check will refuse daily values
        hour, minute = hour.fillna(0), minute.fillna(0)
    return parsed + pd.to_timedelta(hour * 60 + minute, unit="min")


def _irregular_steps(stamps: pd.Series) -> int:
    steps = stamps.dropna().diff().dropna()
    return len(steps) if steps.empty else int((steps != steps.mode().iloc[0]).sum())


def _date_order(day: pd.Series, clock: pd.Series, ampm: pd.Series, wanted: str | None) -> tuple[str | None, bool, str | None]:
    """(order, still open, note) for dates written as two small numbers and a year."""
    parts = day.str.extract(r"^(\d{1,2})-(\d{1,2})-(?:\d{4}|\d{2})$")
    first, second = (pd.to_numeric(parts[i], errors="coerce") for i in (0, 1))
    if first.isna().all():
        return None, False, None  # year-first dates leave nothing to decide
    if first.max() > 12 and second.max() > 12:
        raise DataError("The file mixes date formats (both day/month and month/day).")
    if first.max() > 12:
        return "dmy", False, "The dates are written with the day before the month."
    if second.max() > 12:
        return "mdy", False, "The dates are written with the month before the day."
    if wanted in ("dmy", "mdy"):
        return wanted, False, None
    # Only small numbers: see which reading gives an unbroken time series.
    broken = {order: _irregular_steps(_roll_midnight(_compose(day, clock, ampm, order))[0]) for order in ("dmy", "mdy")}
    best, other = sorted(broken, key=broken.get)
    if broken[other] - broken[best] >= 3:
        return best, False, f"The dates are read as {'day/month' if best == 'dmy' else 'month/day'}, which gives an unbroken time series."
    return "dmy", True, None


def _convert_offsets(parsed: pd.Series, offset: pd.Series) -> tuple[pd.Series, str | None]:
    if offset.notna().mean() < 0.9:
        return parsed, None
    written = set(offset.dropna().str.replace(":", "", regex=False))
    if written <= {"Z", "+0000", "+00"}:
        utc = parsed.dt.tz_localize("UTC")
        return utc.dt.tz_convert(LOCAL_TZ).dt.tz_localize(None), "The times were given in UTC and have been converted to Swedish time."
    return parsed, f"The times carry a time zone ({', '.join(sorted(written)[:3])}). We use the clock times as written."


def _midnight_belongs_to_day_before(parsed: pd.Series) -> pd.Series:
    """Some exports write the last period of a day as 00:00 with the date of the day that ends."""
    seq = parsed.dropna()
    if len(seq) < 2:
        return pd.Series(False, index=parsed.index)
    if (seq.diff().dt.total_seconds() < 0).mean() > 0.8:  # newest first
        seq = seq.iloc[::-1]
    day = seq.dt.normalize()
    time_of_day = seq - day
    midnight = time_of_day == pd.Timedelta(0)
    after_same_day = (day == day.shift()) & (time_of_day.shift() > pd.Timedelta(0))
    rolled = midnight & after_same_day
    if rolled.sum() >= 3 and rolled.sum() >= 0.8 * midnight.iloc[1:].sum():
        return rolled.reindex(parsed.index, fill_value=False)
    return pd.Series(False, index=parsed.index)


def _roll_midnight(parsed: pd.Series) -> tuple[pd.Series, bool]:
    rolled = _midnight_belongs_to_day_before(parsed)
    return parsed.mask(rolled, parsed + _DAY), bool(rolled.any())


def _intervals(parsed: pd.Series) -> tuple[pd.Series, int, str | None]:
    """The length of each row's period, found day by day so that mixed files work."""
    unique = pd.Series(parsed.dropna().sort_values().unique())
    steps = (unique.diff().dt.total_seconds() / 60).iloc[1:]
    if steps.empty:
        raise DataError("The file has only one point in time.")
    common = int(round(steps.mode().iloc[0]))
    if common > 60:
        raise DataError("The file has daily or monthly values. Power peaks only show in hourly or 15-minute values.")
    if common not in _VALID_INTERVALS:
        raise DataError(f"The time steps in the file are uneven ({common} minutes). Upload hourly or 15-minute values.")

    per_day: dict = {}
    for day, group in steps.groupby(unique.iloc[1:].dt.normalize()):
        length = int(round(group.mode().iloc[0]))
        if len(group) >= 4 and length in _VALID_INTERVALS:
            per_day[day] = length
    minutes = parsed.dt.normalize().map(per_day).fillna(common).astype(float)
    used = sorted({int(v) for v in minutes[parsed.notna()].unique()})
    note = None
    if len(used) > 1:
        note = f"The file mixes {' and '.join(f'{v}-minute values' for v in used)}. Each period is counted with its own length."
    return minutes, common, note


def _label(parsed: pd.Series, clock: pd.Series, time_column: str, interval: int, rolled: bool) -> tuple[str, str]:
    if rolled:
        return "end", "The 00:00 value comes last in each day with the same date, so the time marks when the period ends."
    if clock.astype("string").str.match(r"24[:.]00").fillna(False).any():
        return "end", "The file uses 24:00, so the time marks when the period ends."
    words = _words(time_column)
    if re.search(_END_WORDS, words) and not re.search(_START_WORDS, words):
        return "end", f"The column is called “{time_column}”."
    if re.search(_START_WORDS, words):
        return "start", f"The column is called “{time_column}”."
    first, last = parsed.min(), parsed.max()
    if first - first.normalize() == pd.Timedelta(minutes=interval) and last == last.normalize():
        return "end", f"The data starts at {first:%H:%M} and ends at 00:00."
    if first == first.normalize():
        return "start", "The data starts at 00:00."
    return "start", "The file does not show which it is. We have assumed the start of the period: please check."


def read(table: pd.DataFrame, time_column: str | None = None, label: str | None = None, date_order: str | None = None) -> Timeline:
    column, candidates = _pick_time_column(table, time_column)
    parts = table[column].str.extract(STAMP)
    day, clock, ampm, offset = parts[0], parts[1], parts[2], parts[3]
    day = day.str.replace(r"[./]", "-", regex=True)

    clock_column, numbered_hours = None, False
    if clock.isna().all():  # date in one column, time of day in another
        clock_column, found, numbered_hours = _clock_column(table, column)
        if found is not None:
            clock = found

    order, order_open, order_note = _date_order(day, clock, ampm, date_order)
    parsed = _compose(day, clock, ampm, order or "dmy")
    written = parsed - parsed.dt.normalize()  # time of day exactly as in the file
    parsed, rolled = _roll_midnight(parsed)

    # What the time marks is judged from the times as written, before any time zone change.
    minutes, interval, interval_note = _intervals(parsed)
    if label in ("start", "end"):
        chosen, why = label, "Your choice."
    elif numbered_hours:
        chosen, why = "start", "The hour column numbers the hours of the day."
    else:
        chosen, why = _label(parsed, clock, column, interval, rolled)

    parsed, offset_note = _convert_offsets(parsed, offset)
    if offset_note:
        minutes, interval, interval_note = _intervals(parsed)
    start = parsed - pd.to_timedelta(minutes, unit="min") if chosen == "end" else parsed

    notes = [n for n in (order_note, offset_note, interval_note) if n]
    return Timeline(
        time_column=column, clock_column=clock_column, time_columns=candidates, clock=written, start=start,
        minutes=minutes, interval_minutes=interval, label=chosen, label_why=why, date_order=order,
        date_order_open=order_open, notes=notes,
    )
