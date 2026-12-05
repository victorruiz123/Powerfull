"""Checks the user sees before the data is analysed. "error" blocks the analysis."""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_DAYS = 7
IMPOSSIBLE_KW = 1_000_000  # 1 GW: not one company's meter
UNUSUAL_KW = 50_000
_ORDER = {"error": 0, "warn": 1, "info": 2, "ok": 3}


def number(value: float) -> str:
    """English number format: comma between thousands, point before decimals."""
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.2f}".rstrip("0").rstrip(".")


def clock_change(index: pd.DatetimeIndex, month: int) -> np.ndarray:
    """The 02:00 hour on the last Sunday of March (skipped) or October (repeated)."""
    return np.asarray((index.month == month) & (index.day_of_week == 6) & (index.day >= 25) & (index.hour == 2))


def check(
    kw: pd.DataFrame, minutes: pd.Series, total_column: str, *, unreadable_times: int,
    identical_duplicates: int, conflicting_duplicates: int,
) -> list[dict]:
    found: list[dict] = []

    def add(level: str, text: str) -> None:
        found.append({"level": level, "text": text})

    total = kw[total_column]
    valid = total.dropna()
    hours = float(minutes.to_numpy()[total.notna().to_numpy()].sum()) / 60
    if hours < 24 * MIN_DAYS:
        add("error", f"At least {MIN_DAYS} days of readings are needed. The chosen column has {number(hours / 24)} days.")
    if valid.empty or valid.max() <= 0:
        add("error", "The chosen column has no values above zero.")
        return found

    if unreadable_times:
        add("warn", f"{unreadable_times} rows had no readable time and were skipped.")

    missing = int(total.isna().sum())
    if missing:
        add("warn", f"{missing} readings are missing or are not numbers.")
    else:
        add("ok", "Every row has a reading.")

    stamps = kw.index[~kw.index.duplicated()]
    length = minutes[~minutes.index.duplicated()]
    steps = np.diff(stamps.to_numpy()).astype("timedelta64[s]").astype(float) / 60
    gaps = steps - length.to_numpy()[:-1]
    skipped_by_clock = clock_change(stamps[:-1] + pd.to_timedelta(length.to_numpy()[:-1], unit="min"), 3)
    gaps = np.where((gaps > 0.5) & ~(skipped_by_clock & (gaps <= 60)), gaps, 0.0)
    if gaps.sum() > 0:
        span = (stamps[-1] - stamps[0]).total_seconds() / 60 + length.iloc[-1]
        covered = 1 - gaps.sum() / span
        longest = int(np.argmax(gaps))
        text = (
            f"Readings are missing for {number((1 - covered) * 100)}% of the time between the first and last value. "
            f"The longest gap is {number(gaps[longest] / 60)} hours from {stamps[longest]:%Y-%m-%d %H:%M}. "
            "Peaks during a gap cannot be seen."
        )
        add("error" if covered < 0.5 else "warn", text)
    else:
        add("ok", "No gaps in the time series.")

    if conflicting_duplicates > 0.01 * len(kw):
        add("error", f"{conflicting_duplicates} times appear more than once with different values. The file seems to hold "
                     "several sites or meters in the same column. Split the file and upload one at a time.")
    elif conflicting_duplicates:
        add("warn", f"{conflicting_duplicates} times appear more than once with different values. The highest is used.")
    if identical_duplicates:
        add("warn", f"{identical_duplicates} rows were exact duplicates and were removed.")
    if not conflicting_duplicates and not identical_duplicates:
        add("ok", "No repeated times.")

    negative = int((valid < 0).sum())
    if negative > 0.5 * len(valid):
        add("error", "More than half of the values are negative. Wrong column, or power sent out to the grid?")
    elif negative:
        add("warn", f"{negative} values are negative (power sent to the grid?). Check that the right column is chosen.")
    else:
        add("ok", "No negative values.")

    peak = float(valid.max())
    if peak > IMPOSSIBLE_KW:
        add("error", f"The highest power comes out as {number(peak)} kW. That is not plausible for one company: wrong column or unit.")
    elif peak > UNUSUAL_KW:
        add("warn", f"The highest power comes out as {number(peak)} kW, unusually much for one company. Check the column and unit.")
    elif peak < 1:
        add("warn", f"The highest power comes out as only {number(peak)} kW. Check the unit, it may be MWh rather than kWh.")
    else:
        add("ok", f"The power level is plausible (at most {number(peak)} kW).")

    typical_high = float(valid.quantile(0.99))
    spikes = valid[valid > 3 * typical_high] if typical_high > 0 else valid.iloc[:0]
    if len(spikes):
        add("warn", f"{len(spikes)} values are far higher than the rest, up to {number(spikes.max())} kW "
                    f"({spikes.idxmax():%Y-%m-%d %H:%M}). A meter fault? If so, they would decide your peak.")

    # the same non-zero value for a whole day usually means a meter or export problem
    run = (total != total.shift()).cumsum()
    stuck = minutes.where(total.notna() & (total != 0), 0).groupby(run.to_numpy()).sum()
    if stuck.max() >= 24 * 60:
        add("warn", f"The same value repeats for {number(stuck.max() / 60)} hours in a row. The meter may have been stuck.")

    zeros = float((valid == 0).mean())
    if zeros > 0.05:
        add("info", f"{number(zeros * 100)}% of the values are zero.")

    machines = [c for c in kw.columns if c != total_column]
    if machines:
        parts = kw[machines].sum(axis=1, min_count=1)
        above = float((parts.to_numpy() > total.to_numpy() * 1.05 + 0.5).mean())
        if above > 0.05:
            add("warn", f"The machine columns add up to more than the total in {number(above * 100)}% of the readings. "
                        "Is the right column chosen as the total?")

    months = len(set(valid.index.strftime("%Y-%m")))
    if (valid.index.max() - valid.index.min()).days < 360:
        add("info", f"The data covers {months} calendar months. Ideally 12, so that the whole year is visible.")

    return sorted(found, key=lambda c: _ORDER[c["level"]])
