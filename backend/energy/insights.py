"""What the measurements show beyond the totals. Used by the report and given to the agents.

Every figure here is calculated from the data. No language model is involved.
"""
from __future__ import annotations

import pandas as pd

from . import analysis
from .analysis import Tariff, counted, hourly
from .importer import Imported
from .quality import number

NIGHT = (22, 5)  # "when no one works": nights on weekdays, and whole weekends
CUTS = (5, 10, 15)


def _short(column: str) -> str:
    """"Reflow oven (kW)" reads better as "Reflow oven"."""
    return column.removesuffix(" (kW)")


def _billed_hours(series: pd.Series, tariff: Tariff) -> list:
    """The hours that set the fee: each month's highest, or the highest on its three highest days."""
    out: list = []
    for _, month in series.groupby(series.index.strftime("%Y-%m")):
        if tariff.basis == "top3":
            daily = month.groupby(month.index.date).idxmax()
            out += list(month.loc[daily.to_numpy()].nlargest(3).index)
        else:
            out.append(month.idxmax())
    return out


def _idle(index: pd.DatetimeIndex) -> pd.Series:
    start, end = NIGHT
    return pd.Series((index.day_of_week >= 5) | (index.hour >= start) | (index.hour < end), index=index)


def build(data: Imported, tariff: Tariff) -> dict:
    frame = hourly(data)
    total = frame[data.total_column]
    meters = [c for c in frame.columns if c != data.total_column and frame[c].notna().any()]
    valid = total.dropna()
    series = counted(total, tariff)
    days = max(1, len(set(valid.index.date)))
    per_year = 365 / days

    # what makes up the hours that set the fee
    hours = _billed_hours(series, tariff)
    at_total = float(total.loc[hours].mean())
    drivers = [{"name": _short(m), "kw": float(frame[m].reindex(hours).mean())} for m in meters]
    drivers = sorted((d for d in drivers if d["kw"] == d["kw"]), key=lambda d: -d["kw"])
    rest = at_total - sum(d["kw"] for d in drivers)
    unmetered = rest if drivers and rest >= 0 else None

    # mean kW for each weekday and clock hour
    table = valid.groupby([valid.index.day_of_week, valid.index.hour]).mean()
    heatmap = [[float(table[d, h]) if (d, h) in table.index else None for h in range(24)] for d in range(7)]

    # the steepest rise of an ordinary weekday, and which meters make it
    ramp = None
    weekdays = frame[frame.index.day_of_week < 5]
    typical = weekdays.groupby(weekdays.index.hour).median().reindex(range(24))
    steps = typical[data.total_column].diff().dropna()
    if len(steps) and steps.max() > 0:
        to = int(steps.idxmax())
        rises = [{"name": _short(m), "kw": float(typical[m][to] - typical[m][to - 1])} for m in meters]
        ramp = {
            "from_hour": to - 1, "to_hour": to, "kw": float(steps.max()),
            "starts": sorted((r for r in rises if r["kw"] > 0.08 * steps.max()), key=lambda r: -r["kw"]),
        }

    # when no one works
    idle = _idle(valid.index).to_numpy()
    quiet = valid[idle]
    night = None
    if len(quiet):
        rows = []
        for m in meters:
            values = frame[m].reindex(quiet.index).dropna()
            if len(values) and values.mean() >= 0.5:
                rows.append({"name": _short(m), "kw": float(values.mean()), "kwh_per_year": float(values.sum()) * per_year})
        night = {
            "kw": float(quiet.mean()),
            "kwh_per_year": float(quiet.sum()) * per_year,
            "share": float(quiet.sum() / valid.sum()) if valid.sum() else 0.0,
            "meters": sorted(rows, key=lambda r: -r["kwh_per_year"]),
        }

    # what a battery or a load limiter would have to manage to hold every month's peak lower
    months = analysis.monthly(total, tariff)
    by_month = dict(tuple(series.groupby(series.index.strftime("%Y-%m"))))
    shaving = []
    for cut in CUTS:
        power = energy = 0.0
        for row in months:
            excess = (by_month[row["month"]] - row["billed_kw"] * (1 - cut / 100)).clip(lower=0)
            power = max(power, float(excess.max()))
            energy = max(energy, float(excess.groupby(excess.index.date).sum().max()))
        shaving.append({"cut_pct": cut, "kw": power, "kwh": energy})

    peak = float(valid.max())
    return {
        "billed_hours": len(hours),
        "billed_mean_kw": at_total,
        "drivers": drivers,
        "unmetered_kw": unmetered,
        "heatmap": heatmap,
        "ramp": ramp,
        "night": night,
        "shaving": shaving,
        "peak_kw": peak,
        "hours_above_90": float((valid > 0.9 * peak).sum()) * per_year,
        "hours_above_80": float((valid > 0.8 * peak).sum()) * per_year,
        "meters": len(meters),
        "days": days,
    }


def observations(found: dict, start: int) -> list[dict]:
    """The same figures as statements, numbered after the ones already made, so measures can refer to them."""
    out: list[dict] = []

    def add(text: str) -> None:
        out.append({"id": f"D{start + len(out)}", "text": text, "machine": None})

    if found["drivers"]:
        parts = ", ".join(f"{d['name']} {number(round(d['kw']))} kW" for d in found["drivers"])
        rest = "" if found["unmetered_kw"] is None else f" and {number(round(found['unmetered_kw']))} kW without a meter of its own"
        add(f"In the hours that decide the power fee the site draws {number(round(found['billed_mean_kw']))} kW on average: "
            f"{parts}{rest}.")
    ramp = found["ramp"]
    if ramp:
        starts = ", ".join(f"{s['name']} +{number(round(s['kw']))} kW" for s in ramp["starts"])
        add(f"On an ordinary weekday use rises most between {ramp['from_hour']:02d}:00 and {ramp['to_hour']:02d}:00, by "
            f"{number(round(ramp['kw']))} kW." + (f" These rise at the same time: {starts}." if starts else ""))
    night = found["night"]
    if night:
        add(f"At nights (22–05) and weekends the site draws {number(round(night['kw']))} kW on average, about "
            f"{number(round(night['kwh_per_year'], -2))} kWh per year, {number(round(night['share'] * 100))}% of all use.")
        for meter in night["meters"]:
            add(f"{meter['name']} draws {number(round(meter['kw']))} kW on average even at nights and weekends, about "
                f"{number(round(meter['kwh_per_year'], -2))} kWh per year.")
    add(f"Use is above 90% of the highest peak only {number(round(found['hours_above_90']))} hours per year, "
        f"and above 80% {number(round(found['hours_above_80']))} hours per year.")
    ten = next(s for s in found["shaving"] if s["cut_pct"] == 10)
    add(f"Keeping every monthly peak 10% lower with a battery or a load limiter means removing at most "
        f"{number(round(ten['kw']))} kW, and {number(round(ten['kwh']))} kWh on the worst day "
        f"(counted on hourly values).")
    return out


def subscription(months: list[dict], facts: list[dict], after: list[dict] | None = None) -> dict | None:
    """The ceiling in the grid contract against what was actually drawn.

    `months` are the monthly figures from the overview, `facts` the used document facts and
    `after` the months with the chosen measures. Nothing is assumed: without exactly one
    subscribed power on the company's own bill or contract there is no comparison.
    """
    def single(key: str) -> dict | None:
        found = {round(f[key], 2): f for f in facts if f.get(key) and f.get("from_bill")}
        return next(iter(found.values())) if len(found) == 1 else None

    source = single("subscribed_kw")
    if source is None or not months:
        return None
    ceiling = source["subscribed_kw"]
    fee_source = single("overrun_fee")
    fee = fee_source["overrun_fee"] if fee_source else None
    with_measures = {m["month"]: m["after_peak_kw"] for m in after} if after else {}
    rows = [
        {"month": m["month"], "peak_kw": m["peak_kw"], "after_kw": with_measures.get(m["month"]),
         "over_kw": max(0.0, m["peak_kw"] - ceiling)}
        for m in months
    ]

    def yearly(values: list[float]) -> float:
        return sum(values) / len(values) * 12

    return {
        "kw": ceiling,
        "file": source["file"],
        "quote": source["quote"],
        "overrun_fee": fee,
        "months": rows,
        "months_over": sum(r["over_kw"] > 0 for r in rows),
        "months_over_after": sum((r["after_kw"] or 0) > ceiling for r in rows) if with_measures else None,
        "max_over_kw": max(r["over_kw"] for r in rows),
        "highest_kw": max(r["peak_kw"] for r in rows),
        "highest_after_kw": max(with_measures.values()) if with_measures else None,
        "annual_sek": None if fee is None else yearly([r["over_kw"] * fee for r in rows]),
        "annual_after_sek": None if fee is None or not with_measures else yearly(
            [max(0.0, (r["after_kw"] or r["peak_kw"]) - ceiling) * fee for r in rows]),
    }


def subscription_observation(found: dict, start: int) -> dict:
    text = (
        f"The subscribed power according to {found['file']} is {number(round(found['kw']))} kW. The month's highest hour "
        f"has been above it in {found['months_over']} of {len(found['months'])} months, at most {number(round(found['max_over_kw']))} kW above."
    )
    if found["annual_sek"]:
        text += f" That is about SEK {number(round(found['annual_sek'], -2))} per year in overrun fees."
    return {"id": f"D{start}", "text": text, "machine": None}
