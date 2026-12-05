"""Checks the user sees before the data is analysed. "error" blocks the analysis."""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_DAYS = 7
IMPOSSIBLE_KW = 1_000_000  # 1 GW: not one company's meter
UNUSUAL_KW = 50_000
_ORDER = {"error": 0, "warn": 1, "info": 2, "ok": 3}


def number(value: float) -> str:
    """Swedish number format: space between thousands, comma before decimals."""
    text = f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.2f}".rstrip("0").rstrip(".")
    return text.replace(",", " ").replace(".", ",")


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
        add("error", f"Det behövs minst {MIN_DAYS} dagars mätvärden. Den valda kolumnen har {number(hours / 24)} dagar.")
    if valid.empty or valid.max() <= 0:
        add("error", "Den valda kolumnen har inga positiva värden.")
        return found

    if unreadable_times:
        add("warn", f"{unreadable_times} rader saknade läsbar tidpunkt och hoppades över.")

    missing = int(total.isna().sum())
    if missing:
        add("warn", f"{missing} mätvärden saknas eller är inte siffror.")
    else:
        add("ok", "Alla rader har ett mätvärde.")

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
            f"Det saknas mätperioder: {number((1 - covered) * 100)} % av tiden mellan första och sista värdet. "
            f"Längsta luckan är {number(gaps[longest] / 60)} timmar från {stamps[longest]:%Y-%m-%d %H:%M}. "
            "Toppar under en lucka syns inte."
        )
        add("error" if covered < 0.5 else "warn", text)
    else:
        add("ok", "Inga luckor i tidsserien.")

    if conflicting_duplicates > 0.01 * len(kw):
        add("error", f"{conflicting_duplicates} tidpunkter förekommer flera gånger med olika värden. Filen verkar innehålla "
                     "flera anläggningar eller mätare i samma kolumn. Dela upp filen och ladda upp en i taget.")
    elif conflicting_duplicates:
        add("warn", f"{conflicting_duplicates} tidpunkter förekommer flera gånger med olika värden. Det högsta används.")
    if identical_duplicates:
        add("warn", f"{identical_duplicates} rader var exakta dubbletter och togs bort.")
    if not conflicting_duplicates and not identical_duplicates:
        add("ok", "Inga dubbla tidsstämplar.")

    negative = int((valid < 0).sum())
    if negative > 0.5 * len(valid):
        add("error", "Mer än hälften av värdena är negativa. Fel kolumn, eller export till nätet?")
    elif negative:
        add("warn", f"{negative} värden är negativa (el ut på nätet?). Kontrollera att rätt kolumn är vald.")
    else:
        add("ok", "Inga negativa värden.")

    peak = float(valid.max())
    if peak > IMPOSSIBLE_KW:
        add("error", f"Högsta effekten blir {number(peak)} kW. Det är orimligt för ett företag: fel kolumn eller enhet.")
    elif peak > UNUSUAL_KW:
        add("warn", f"Högsta effekten blir {number(peak)} kW, ovanligt mycket för ett företag. Kontrollera kolumn och enhet.")
    elif peak < 1:
        add("warn", f"Högsta effekten blir bara {number(peak)} kW. Kontrollera enheten, den kan vara MWh i stället för kWh.")
    else:
        add("ok", f"Effektnivån är rimlig (högst {number(peak)} kW).")

    typical_high = float(valid.quantile(0.99))
    spikes = valid[valid > 3 * typical_high] if typical_high > 0 else valid.iloc[:0]
    if len(spikes):
        add("warn", f"{len(spikes)} värden är extremt mycket högre än resten, som mest {number(spikes.max())} kW "
                    f"({spikes.idxmax():%Y-%m-%d %H:%M}). Mätfel? De avgör i så fall effekttoppen.")

    # the same non-zero value for a whole day usually means a meter or export problem
    run = (total != total.shift()).cumsum()
    stuck = minutes.where(total.notna() & (total != 0), 0).groupby(run.to_numpy()).sum()
    if stuck.max() >= 24 * 60:
        add("warn", f"Samma värde upprepas i {number(stuck.max() / 60)} timmar i sträck. Mätaren kan ha stått still.")

    zeros = float((valid == 0).mean())
    if zeros > 0.05:
        add("info", f"{number(zeros * 100)} % av värdena är noll.")

    machines = [c for c in kw.columns if c != total_column]
    if machines:
        parts = kw[machines].sum(axis=1, min_count=1)
        above = float((parts.to_numpy() > total.to_numpy() * 1.05 + 0.5).mean())
        if above > 0.05:
            add("warn", f"Maskinkolumnerna är tillsammans större än totalen i {number(above * 100)} % av mätperioderna. "
                        "Är rätt kolumn vald som total?")

    months = len(set(valid.index.strftime("%Y-%m")))
    if (valid.index.max() - valid.index.min()).days < 360:
        add("info", f"Datan täcker {months} kalendermånader. Helst 12, så att hela året syns.")

    return sorted(found, key=lambda c: _ORDER[c["level"]])
