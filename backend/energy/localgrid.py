"""The company on its local grid: tomorrow, the neighbours, and what could be traded.

The neighbours are the three companies on feeder F-01 in the team's synthetic sandbox
(data/sandbox, one sample day used as their tomorrow). The sandbox has no power limits and no
prices, so those are assumptions of this demonstration. The company's own tomorrow is forecast
from its recent working days. All matching and all arithmetic is done here with fixed rules;
no language model calculates anything. No equipment is controlled and no money moves.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from . import analysis, config
from .importer import Imported

FOLDER = config.ROOT / "data" / "sandbox"
FEEDER = "F-01"
NAME = "Local grid F-01"
# not in the sandbox: power limit in kW, and the price in SEK per kW and hour
TERMS = {"C001": (250.0, 1.0), "C002": (380.0, 0.6), "C003": (260.0, 0.8)}
HOURS = 24
HISTORY_DAYS = 28  # what your own forecast looks back on
MIN_DAYS = 5  # working days needed in that stretch
HIGH_QUANTILE = 0.95  # "at most": 19 working days in 20 have stayed below it
LIMIT_SHARE = 0.9  # the assumed power limit, as a share of a usual monthly peak
MIN_KW = 5  # smaller amounts are not worth a person's time
MIN_KW_HOURS = 10  # nor is a trade that is small in both size and length
MAX_TRADES = 6  # the largest ones; more than this is not a list anyone decides on
SIMILAR = 0.6  # hours next to each other are one trade if the smaller amount is at least this share of the larger
BUSY_HOURS = 3


@dataclass(frozen=True)
class Neighbour:
    id: str
    name: str
    sector: str
    limit: float
    price: float
    load: tuple[float, ...]  # the highest quarter-hour of each hour

    def short(self, hour: int) -> int:
        """kW it would go above its limit, rounded up."""
        return max(0, math.ceil(self.load[hour] - self.limit - 0.01))

    def spare(self, hour: int) -> int:
        """kW it has free under its limit, rounded down."""
        return max(0, math.floor(self.limit - self.load[hour] + 0.01))


def _rows(path: Path) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"The example grid file {path.name} is missing from {path.parent}")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


@lru_cache(maxsize=4)
def neighbours(folder: Path = FOLDER, feeder: str = FEEDER) -> tuple[Neighbour, ...]:
    listed = [r for r in _rows(folder / "companies.csv") if r["feeder_id"] == feeder]
    loads: dict[str, list] = {r["company_id"]: [None] * HOURS for r in listed}
    for row in _rows(folder / "load_15min.csv"):
        key = row["company_id"]
        if key in loads:
            hour = int(row["timestamp_local"].split()[-1].split(":")[0])
            loads[key][hour] = max(float(row["total_load_kw"]), loads[key][hour] or 0.0)
    if not listed or any(None in load for load in loads.values()):
        raise ValueError("The example grid does not hold a complete day for every company")
    return tuple(
        Neighbour(r["company_id"], r["company_name"], r["sector"], *TERMS.get(r["company_id"], (0.0, 1.0)),
                  tuple(loads[r["company_id"]]))
        for r in listed
    )


# --- your own tomorrow -----------------------------------------------------------

def next_working_day(today: date) -> date:
    """The day the plan is for. Public holidays are not known here."""
    out = today + timedelta(days=1)
    while out.weekday() >= 5:
        out += timedelta(days=1)
    return out


def recent_days(data: Imported) -> pd.DataFrame:
    """The working days within the last weeks of the data, hour by hour."""
    frame = analysis.hourly(data)
    last = frame[data.total_column].dropna().index.max().normalize()
    return frame[(frame.index >= last - pd.Timedelta(days=HISTORY_DAYS - 1)) & (frame.index.day_of_week < 5)]


def forecast(data: Imported) -> dict:
    """What each hour of a working day usually draws, and what it stays below on 19 days in 20."""
    series = recent_days(data)[data.total_column].dropna()
    days = series.index.normalize().nunique()
    if days < MIN_DAYS:
        raise ValueError(f"At least {MIN_DAYS} working days within the last {HISTORY_DAYS} days of your data are "
                         "needed to forecast tomorrow.")
    by_hour = series.groupby(series.index.hour)
    typical = by_hour.median().reindex(range(HOURS))
    high = by_hour.quantile(HIGH_QUANTILE).reindex(range(HOURS))
    if typical.isna().any():
        raise ValueError("Some hours of the day have no readings on recent working days, so tomorrow cannot be forecast.")
    return {
        "typical": [round(float(v), 1) for v in typical],
        "high": [round(float(v), 1) for v in high],
        "days": int(days),
        "from": str(series.index.min().date()),
        "to": str(series.index.max().date()),
    }


def default_limit(months: list[dict]) -> float:
    """The assumed power limit: a tenth below a usual monthly peak, in round figures."""
    full = [m["billed_kw"] for m in months if not m["partial"]] or [m["billed_kw"] for m in months]
    value = float(np.median(full)) * LIMIT_SHARE
    step = 10 if value >= 200 else 5 if value >= 20 else 1
    return float(max(step, round(value / step) * step))


# --- what can be traded -------------------------------------------------------------

def _matches(high: list[float], limit: float, others: tuple[Neighbour, ...]) -> list[dict]:
    """Hour by hour: buy what you may go above your limit, or sell what neighbours lack."""
    out: list[dict] = []
    for hour in range(HOURS):
        over = math.ceil(high[hour] - limit - 0.01)
        under = math.floor(limit - high[hour] + 0.01)
        if over >= MIN_KW:
            kind, left = "buy", over
            offers = sorted(((n.spare(hour), n) for n in others), key=lambda o: (o[1].price, -o[0]))
        elif under >= MIN_KW:
            kind, left = "sell", under
            offers = sorted(((n.short(hour), n) for n in others), key=lambda o: (-o[1].price, -o[0]))
        else:
            continue
        for available, neighbour in offers:
            amount = min(left, available)
            if amount < MIN_KW:
                continue
            out.append({"kind": kind, "company_id": neighbour.id, "hour": hour, "kw": amount})
            left -= amount
    return out


def suggestions(you: dict, limit: float, others: tuple[Neighbour, ...]) -> list[dict]:
    """Matches in neighbouring hours with the same company and about the same size become one."""
    windows: list[dict] = []
    for match in sorted(_matches(you["high"], limit, others), key=lambda m: (m["kind"], m["company_id"], m["hour"])):
        last = windows[-1] if windows else None
        if (last and (last["kind"], last["company_id"], last["to"]) == (match["kind"], match["company_id"], match["hour"])
                and min(last["kw"], match["kw"]) >= SIMILAR * max(last["kw"], match["kw"])):
            last["to"] += 1
            last["kw"] = min(last["kw"], match["kw"])  # what holds all through the window
        else:
            windows.append({"kind": match["kind"], "company_id": match["company_id"],
                            "from": match["hour"], "to": match["hour"] + 1, "kw": match["kw"]})
    def size(window: dict) -> int:
        return window["kw"] * (window["to"] - window["from"])

    windows = sorted((w for w in windows if size(w) >= MIN_KW_HOURS), key=size, reverse=True)[:MAX_TRADES]
    by_id = {n.id: n for n in others}
    total = grid_total(you["typical"], others)
    busiest = set(busy_hours(total))
    out = []
    for window in sorted(windows, key=lambda w: (w["from"], w["kind"], w["company_id"])):
        neighbour = by_id[window["company_id"]]
        hours = range(window["from"], window["to"])
        out.append({
            "id": f"{window['kind']}-{neighbour.id}-{window['from']}-{window['to']}",
            **window,
            "company": neighbour.name,
            "price": neighbour.price,
            "sek": round(window["kw"] * len(hours) * neighbour.price),
            "your_high_kw": round(max(you["high"][h] for h in hours)),
            "their_kw": max((neighbour.spare if window["kind"] == "buy" else neighbour.short)(h) for h in hours),
            "grid_busy": any(h in busiest for h in hours),
        })
    return out


def grid_total(you: list[float], others: tuple[Neighbour, ...]) -> list[float]:
    return [round(you[h] + sum(n.load[h] for n in others), 1) for h in range(HOURS)]


def busy_hours(total: list[float]) -> list[int]:
    return sorted(sorted(range(HOURS), key=lambda h: total[h], reverse=True)[:BUSY_HOURS])


def _windows(values: list[int]) -> list[dict]:
    """Stretches of hours with something of at least the smallest amount."""
    out: list[dict] = []
    for hour, value in enumerate(values):
        if value < MIN_KW:
            continue
        if out and out[-1]["to"] == hour:
            out[-1]["to"] += 1
            out[-1]["kw"] = max(out[-1]["kw"], value)
        else:
            out.append({"from": hour, "to": hour + 1, "kw": value})
    return out


def requests(others: tuple[Neighbour, ...]) -> list[dict]:
    """What each neighbour asks for tomorrow: when it is short, and how much it can spare."""
    return [
        {
            "id": n.id, "name": n.name, "sector": n.sector, "limit_kw": n.limit, "price": n.price,
            "wants": _windows([n.short(h) for h in range(HOURS)]),
            "spare": [n.spare(h) for h in range(HOURS)],
        }
        for n in others
    ]


def tomorrow(data: Imported, months: list[dict], own_limit: float | None, today: date) -> dict:
    """Everything the marketplace shows, apart from the agent's words and the user's answers."""
    others = neighbours()
    you = forecast(data)
    assumed = default_limit(months)
    limit = float(own_limit) if own_limit else assumed
    total = grid_total(you["typical"], others)
    day = next_working_day(today)
    return {
        "date": day.isoformat(),
        "is_tomorrow": day == today + timedelta(days=1),
        "grid": {"name": NAME, "total": total, "capacity": round(limit + sum(n.limit for n in others)),
                 "busy": busy_hours(total)},
        "limit": {"kw": limit, "assumed_kw": assumed, "own": bool(own_limit)},
        "you": you,
        "neighbours": requests(others),
        "suggestions": suggestions(you, limit, others),
    }


# --- what the report's measures mean for the grid ----------------------------------------

def _change(data: Imported, frame: pd.DataFrame, measures: list[dict]) -> np.ndarray:
    """kW more or less in each hour of an average recent working day, with these measures."""
    after, _ = analysis.apply(frame, data.total_column, measures)
    difference = (after - frame[data.total_column]).dropna()
    return difference.groupby(difference.index.hour).mean().reindex(range(HOURS)).fillna(0.0).to_numpy()


def picture(data: Imported, measures: list[dict], selected: list[str]) -> dict | None:
    """The grid on a usual working day, with and without the ticked measures.

    `relief` is how many kW each measure takes off your use at the grid's busiest hour
    (negative: it adds some). None when the data cannot say anything about a usual day.
    """
    try:
        others = neighbours()
        you = forecast(data)
    except ValueError:
        return None
    frame = recent_days(data)
    total = grid_total(you["typical"], others)
    busiest = max(range(HOURS), key=total.__getitem__)
    usable = [m for m in measures if m["type"] in ("shift", "reduce") and not m.get("rejected")]
    relief = {m["id"]: round(float(-_change(data, frame, [m])[busiest]), 1) for m in usable}
    chosen = [m for m in usable if m["id"] in selected]
    after = None
    if chosen:
        change = _change(data, frame, chosen)
        after = [round(max(0.0, v + float(change[h])), 1) for h, v in enumerate(you["typical"])]
    return {
        "name": NAME,
        "companies": [n.name for n in others],
        "you": you["typical"],
        "others": [round(sum(n.load[h] for n in others), 1) for h in range(HOURS)],
        "after": after,
        "busiest_hour": busiest,
        "busy": busy_hours(total),
        "relief": relief,
        "relief_chosen": round(you["typical"][busiest] - after[busiest], 1) if after else 0.0,
    }


def observation(data: Imported, number: int) -> dict | None:
    """One line for the report's AI agents, so that their proposals can help the grid too."""
    try:
        total = grid_total(forecast(data)["typical"], neighbours())
    except ValueError:
        return None
    busy = ", ".join(f"{h:02d}:00" for h in busy_hours(total))
    calm = ", ".join(f"{h:02d}:00" for h in sorted(sorted(range(HOURS), key=total.__getitem__)[:BUSY_HOURS]))
    return {
        "id": f"D{number}",
        "text": f"On the local grid shared with neighbouring example companies, total demand on a usual working day "
                f"is highest in the hours starting {busy} and lowest in the hours starting {calm}. Moving use away "
                "from the busy hours helps the grid stay balanced.",
        "machine": None,
        "from": "Local grid (example companies)",
    }
