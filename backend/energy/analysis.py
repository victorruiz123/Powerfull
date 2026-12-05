"""Peak analysis and what-if calculation. All money and kW figures in the app come from here."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

import numpy as np
import pandas as pd

from .importer import Imported
from .quality import number

BASES = ("max", "top3")
WINDOWS = ("all", "weekdays_6_22")
FULL_MONTH_DAYS = 20
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@dataclass
class Tariff:
    """How the company's grid operator charges for power. Taken from their invoice."""

    fee: float = 97.0  # SEK per kW and month; example value, Ellevio L04L 2027
    basis: str = "max"  # "max": highest hour; "top3": mean of the highest hour on the 3 highest days
    window: str = "all"  # "all" hours, or only "weekdays_6_22"

    def __post_init__(self):
        if self.basis not in BASES or self.window not in WINDOWS:
            raise ValueError("Unknown power fee setting")
        if not 0 <= self.fee <= 10_000:
            raise ValueError("The power fee must be between SEK 0 and 10,000 per kW and month")

    def as_dict(self) -> dict:
        return asdict(self)


def hourly(data: Imported) -> pd.DataFrame:
    """Hourly mean kW: the energy in the hour divided by the time that was measured.

    Each reading is weighted by the length of its own period, so quarter-hour and
    hourly readings can be mixed. An hour counts only if at least half of it was measured.
    """
    energy = data.kw.fillna(0).mul(data.minutes, axis=0).resample("h").sum()
    covered = data.kw.notna().mul(data.minutes, axis=0).resample("h").sum()
    return (energy / covered).where(covered >= 30)


def energy_kwh(data: Imported) -> pd.Series:
    """Energy used in each measurement period of the total column."""
    return data.kw[data.total_column] * data.minutes / 60


def measurement_stats(data: Imported) -> dict:
    """Figures straight from the measurements, shown before the user confirms them."""
    power = data.kw[data.total_column]
    energy = energy_kwh(data)
    measured_hours = float(data.minutes.to_numpy()[power.notna().to_numpy()].sum()) / 60
    return {
        "rows": len(power),
        "start": power.index[0].isoformat(),
        "end": power.index[-1].isoformat(),
        "interval_minutes": data.interval_minutes,
        "max_interval_kwh": float(energy.max()),
        "max_interval_kw": float(power.max()),
        "max_interval_time": power.idxmax().isoformat(),
        "max_hourly_kw": float(hourly(data)[data.total_column].max()),
        "total_kwh": float(energy.sum()),
        "mean_kw": float(energy.sum()) / measured_hours,
    }


def counted(series: pd.Series, tariff: Tariff) -> pd.Series:
    """Only the hours the power fee looks at."""
    if tariff.window == "weekdays_6_22":
        index = series.index
        series = series[(index.day_of_week < 5) & (index.hour >= 6) & (index.hour < 22)]
    return series.dropna()


def _billed(month: pd.Series, tariff: Tariff) -> float:
    if tariff.basis == "top3":
        return float(month.groupby(month.index.date).max().nlargest(3).mean())
    return float(month.max())


def monthly(total: pd.Series, tariff: Tariff) -> list[dict]:
    rows = []
    for key, month in counted(total, tariff).groupby(lambda t: t.strftime("%Y-%m")):
        billed = _billed(month, tariff)
        days = len(set(month.index.date))
        rows.append(
            {
                "month": key,
                "billed_kw": billed,
                "peak_kw": float(month.max()),
                "peak_time": month.idxmax().isoformat(),
                "days": days,
                "partial": days < (FULL_MONTH_DAYS if tariff.window == "all" else FULL_MONTH_DAYS * 0.7),
                "fee_sek": billed * tariff.fee,
            }
        )
    return rows


def _typical(rows: list[dict]) -> list[dict]:
    """Months used for yearly figures: the complete ones, or all if none is complete."""
    return [r for r in rows if not r["partial"]] or rows


def per_year(rows: list[dict], values: list[float]) -> float:
    full = {r["month"] for r in _typical(rows)}
    chosen = [v for r, v in zip(rows, values) if r["month"] in full]
    return float(np.mean(chosen) * 12) if chosen else 0.0


def _longest_run(flags: np.ndarray) -> int:
    best = run = 0
    for flag in flags:
        run = run + 1 if flag else 0
        best = max(best, run)
    return best


def levels(total: pd.Series, tariff: Tariff) -> list[dict]:
    """What it takes to keep every month's peak a given percentage lower."""
    rows = monthly(total, tariff)
    series = counted(total, tariff)
    by_month = dict(tuple(series.groupby(series.index.strftime("%Y-%m"))))  # once, not per level
    out = []
    for cut in (5, 10, 15, 20):
        savings, hours, energy, longest = [], [], [], 0
        for row in rows:
            month = by_month[row["month"]]
            cap = row["billed_kw"] * (1 - cut / 100)
            savings.append((row["billed_kw"] - _billed(month.clip(upper=cap), tariff)) * tariff.fee)
            above = month > cap
            hours.append(float(above.sum()))
            energy.append(float((month - cap).clip(lower=0).sum()))
            # a run is only continuous if the hours are next to each other in time
            full = above.reindex(pd.date_range(month.index[0], month.index[-1], freq="h"), fill_value=False)
            longest = max(longest, _longest_run(full.to_numpy()))
        typical = {r["month"] for r in _typical(rows)}
        pick = [i for i, r in enumerate(rows) if r["month"] in typical]
        out.append(
            {
                "cut_pct": cut,
                "annual_saving_sek": per_year(rows, savings),
                "hours_per_month": float(np.mean([hours[i] for i in pick])),
                "longest_run_h": longest,
                "kwh_per_month": float(np.mean([energy[i] for i in pick])),
                "kw_cut": float(np.mean([rows[i]["billed_kw"] * cut / 100 for i in pick])),
            }
        )
    return out


def overview(data: Imported, tariff: Tariff) -> dict:
    frame = hourly(data)
    total = frame[data.total_column]
    valid = total.dropna()
    rows = monthly(total, tariff)
    stats = measurement_stats(data)
    if not rows:
        raise ValueError("The data has no hours that the power fee counts")
    weekday = valid.index.day_of_week < 5
    profile = {
        name: [None if pd.isna(v) else float(v) for v in valid[mask].groupby(valid[mask].index.hour).median().reindex(range(24))]
        for name, mask in (("weekday", weekday), ("weekend", ~weekday))
    }

    ranked = counted(total, tariff).sort_values(ascending=False)
    top50 = ranked.head(50)
    machines = [c for c in frame.columns if c != data.total_column]
    # "At peak" means the five highest hours of every month, where the fee is decided.
    peak_hours = ranked.groupby(ranked.index.strftime("%Y-%m")).head(5).index

    # the highest counted hour of every day
    billable = counted(total, tariff)
    daily = [
        {"date": moment.date().isoformat(), "time": moment.isoformat(), "kw": float(billable[moment])}
        for moment in billable.groupby(billable.index.normalize()).idxmax()
    ]

    seen_days: set = set()
    top_hours = []
    for moment, value in ranked.items():
        if moment.date() in seen_days:
            continue
        seen_days.add(moment.date())
        running = {m: float(frame.at[moment, m]) for m in machines if pd.notna(frame.at[moment, m])}
        rest = float(value) - sum(running.values())
        top_hours.append(
            {
                "time": moment.isoformat(),
                "kw": float(value),
                "machines": running,
                # Only meaningful if the machine meters sit below the total meter.
                "unmetered_kw": rest if running and rest >= 0 else None,
            }
        )
        if len(top_hours) == 10:
            break

    return {
        "start": valid.index[0].date().isoformat(),
        "end": valid.index[-1].date().isoformat(),
        "days": len(set(valid.index.date)),
        "total_kwh": stats["total_kwh"],
        "peak_kw": float(valid.max()),
        "peak_time": valid.idxmax().isoformat(),
        "mean_kw": stats["mean_kw"],
        "max_interval_kw": stats["max_interval_kw"],
        "interval_minutes": data.interval_minutes,
        "base_kw": float(valid.quantile(0.05)),
        "months": rows,
        "daily": daily,
        "annual_fee_sek": per_year(rows, [r["fee_sek"] for r in rows]),
        "full_months": sum(not r["partial"] for r in rows),
        "profile": profile,
        "top_hours": top_hours,
        "peak_hours_of_day": [int((top50.index.hour == h).sum()) for h in range(24)],
        "peak_weekdays": [int((top50.index.day_of_week == d).sum()) for d in range(7)],
        "machines": [
            {
                "name": m,
                "mean_kw": float(frame[m].mean()),
                "max_kw": float(frame[m].max()),
                "at_peak_kw": float(frame[m].reindex(peak_hours).mean()),
            }
            for m in machines
            if frame[m].notna().any()
        ],
    }


def observations(overview: dict, levels: list[dict]) -> list[dict]:
    """Plain statements calculated from the measurements. Measures refer to them by id."""
    out: list[dict] = []

    def add(text: str, machine: str | None = None) -> None:
        out.append({"id": f"D{len(out) + 1}", "text": text, "machine": machine})

    peak = datetime.fromisoformat(overview["peak_time"])
    add(f"The highest hour was {number(overview['peak_kw'])} kW, {WEEKDAYS[peak.weekday()]} {peak:%Y-%m-%d} at {peak:%H:%M}.")
    add(f"The base load (the lowest 5% of hours) is about {number(overview['base_kw'])} kW.")

    weekday = overview["profile"]["weekday"]
    known = [(value, hour) for hour, value in enumerate(weekday) if value is not None]
    if known:
        high, high_hour = max(known)
        low, low_hour = min(known)
        add(f"On an ordinary weekday power is highest at {high_hour:02d}:00 (about {number(high)} kW) and lowest at "
            f"{low_hour:02d}:00 (about {number(low)} kW).")
        steps = [(weekday[h] - weekday[h - 1], h) for h in range(1, 24) if weekday[h] is not None and weekday[h - 1] is not None]
        if steps and max(steps)[0] > 0.1 * high:
            rise, hour = max(steps)
            add(f"The biggest rise on an ordinary weekday is between {hour - 1:02d}:00 and {hour:02d}:00: +{number(rise)} kW.")
    weekend = [v for v in overview["profile"]["weekend"] if v is not None]
    if weekend:
        add(f"On an ordinary weekend day power is around {number(float(np.median(weekend)))} kW.")

    by_hour = overview["peak_hours_of_day"]
    total = sum(by_hour)
    if total:
        first = max(range(24), key=lambda h: sum(by_hour[(h + i) % 24] for i in range(3)))
        inside = sum(by_hour[(first + i) % 24] for i in range(3))
        add(f"{inside} of the {total} highest hours are between {first:02d}:00 and {(first + 3) % 24:02d}:00.")
        spread = ", ".join(f"{WEEKDAYS[d]} {n}" for d, n in enumerate(overview["peak_weekdays"]) if n)
        add(f"The {total} highest hours by weekday: {spread}.")

    months = overview["months"]
    if len(months) > 1:
        lowest = min(months, key=lambda m: m["peak_kw"])
        highest = max(months, key=lambda m: m["peak_kw"])
        add(f"Monthly peaks range from {number(lowest['peak_kw'])} kW ({lowest['month']}) to "
            f"{number(highest['peak_kw'])} kW ({highest['month']}).")
    ten = next((level for level in levels if level["cut_pct"] == 10), None)
    if ten:
        add(f"Keeping every monthly peak 10% lower (about {number(ten['kw_cut'])} kW) means handling roughly "
            f"{number(ten['hours_per_month'])} hours a month, at most {ten['longest_run_h']} hours in a row.")

    for machine in overview["machines"]:
        add(f"The meter {machine['name']} draws {number(machine['mean_kw'])} kW on average, at most "
            f"{number(machine['max_kw'])} kW, and {number(machine['at_peak_kw'])} kW when the peaks happen.", machine["name"])
    return out


# --- what-if -----------------------------------------------------------------

def _in_window(hours: np.ndarray, window: list[int]) -> np.ndarray:
    start, end = window
    if start < end:
        return (hours >= start) & (hours < end)
    return (hours >= start) | (hours < end)  # wraps past midnight


def apply(frame: pd.DataFrame, total_column: str, measures: list[dict]) -> tuple[pd.Series, dict]:
    """Apply measures one after another to the same profile, so nothing is counted twice.

    Returns the new total and the kWh moved, removed and asked to move over the period.
    A measure with a measured column uses that machine's real readings. Otherwise it
    assumes the stated kW is running in every blocked hour. A moved load never draws
    more than its own maximum, so what does not fit in the new hours stays where it was.
    With "keep_kw" that much keeps running (holding heat, a lowest charging power) and
    only what is above it is moved or removed.
    """
    work = frame.copy()
    hours = work.index.hour.to_numpy()
    weekdays = work.index.day_of_week.to_numpy() < 5
    days = work.index.normalize()
    energy = {"moved": 0.0, "removed": 0.0, "to_move": 0.0}

    for measure in measures:
        if measure["type"] not in ("shift", "reduce"):
            continue
        total = work[total_column]
        active = weekdays if measure["days"] == "weekdays" else np.ones(len(work), dtype=bool)
        block = active & _in_window(hours, measure["block"]) & total.notna().to_numpy()
        column = measure.get("column")
        if column:
            load = work[column].fillna(0).clip(lower=0)
            if measure.get("kw"):
                load = load.clip(upper=measure["kw"])
        else:
            load = pd.Series(float(measure["kw"]), index=work.index)
        if measure.get("keep_kw"):
            load = (load - measure["keep_kw"]).clip(lower=0)
        taken = load.where(block, 0.0).clip(upper=total.fillna(0).clip(lower=0))
        added = pd.Series(0.0, index=work.index)

        if measure["type"] == "shift":
            target = active & _in_window(hours, measure["move"]) & ~block & total.notna().to_numpy()
            if column:  # room left under the highest power this machine has ever drawn
                room = (frame[column].max() - work[column].fillna(0)).clip(lower=0)
            else:
                room = pd.Series(float(measure["kw"]), index=work.index)
            room = room.where(target, 0.0)
            day_room = room.groupby(days).transform("sum")
            day_wanted = taken.groupby(days).transform("sum")
            fits = np.minimum(day_wanted, day_room)
            energy["to_move"] += float(taken.sum())
            taken = taken * (fits / day_wanted.where(day_wanted > 0)).fillna(0.0)
            added = (fits * room / day_room.where(day_room > 0)).fillna(0.0)
            energy["moved"] += float(taken.sum())
        else:
            energy["removed"] += float(taken.sum())

        work[total_column] = total - taken + added
        if column:
            work[column] = work[column] - taken + added.where(work[column].notna(), 0.0)

    return work[total_column], energy


def best_combination(data: Imported, tariff: Tariff, measures: list[dict]) -> list[str]:
    """Ids of the measures that lower the bill when counted together."""
    alone = [(evaluate(data, tariff, [m])["annual_saving_sek"], m) for m in measures if m["type"] != "advice"]
    chosen: list[dict] = []
    best = 0.0
    for _, measure in sorted(alone, key=lambda pair: pair[0], reverse=True):
        together = evaluate(data, tariff, [*chosen, measure])["annual_saving_sek"]
        if together > best + 500:  # smaller than that is noise
            chosen.append(measure)
            best = together
    return [m["id"] for m in chosen]


def evaluate(data: Imported, tariff: Tariff, measures: list[dict]) -> dict:
    """Re-bill the profile with the measures applied. Estimates only."""
    frame = hourly(data)
    before_total = frame[data.total_column]
    after_total, energy = apply(frame, data.total_column, measures)
    before, after = monthly(before_total, tariff), monthly(after_total, tariff)
    savings = [b["fee_sek"] - a["fee_sek"] for b, a in zip(before, after)]
    typical = {r["month"] for r in _typical(before)}
    cuts = [b["billed_kw"] - a["billed_kw"] for b, a in zip(before, after) if b["month"] in typical]

    # The day with the highest counted hour shows the effect best.
    worst = counted(before_total, tariff).idxmax().normalize()
    day = pd.date_range(worst, periods=24, freq="h")

    def values(series: pd.Series) -> list:
        return [None if pd.isna(v) else float(v) for v in series.reindex(day)]

    days = max(1, len(set(before_total.dropna().index.date)))

    # A fee set by the worst hours forgives nothing: the same, but with each month's highest day left as it was.
    forgotten = after_total.copy()
    dates = forgotten.index.normalize()
    billed = counted(before_total, tariff)
    for _, month in billed.groupby(billed.index.strftime("%Y-%m")):
        same_day = dates == month.idxmax().normalize()
        forgotten[same_day] = before_total[same_day]
    missed = [b["fee_sek"] - f["fee_sek"] for b, f in zip(before, monthly(forgotten, tariff))]

    return {
        "annual_saving_sek": per_year(before, savings),
        "annual_saving_missed_sek": per_year(before, missed),
        "avg_peak_cut_kw": float(np.mean(cuts)),
        "kwh_moved_per_year": energy["moved"] * 365 / days,
        "kwh_removed_per_year": energy["removed"] * 365 / days,
        # Share of the load that fits in the hours it is meant to move to.
        "fit_share": energy["moved"] / energy["to_move"] if energy["to_move"] else 1.0,
        "months": [
            {"month": b["month"], "partial": b["partial"], "before_kw": b["billed_kw"], "after_kw": a["billed_kw"], "saving_sek": s,
             "before_peak_kw": b["peak_kw"], "after_peak_kw": a["peak_kw"]}
            for b, a, s in zip(before, after, savings)
        ],
        "peak_day": {"date": worst.date().isoformat(), "before": values(before_total), "after": values(after_total)},
    }
