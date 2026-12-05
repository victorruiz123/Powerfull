"""Put several measurement files together into one picture of the site.

Each file gets a role. "main" files show the whole site (their periods are joined and
overlaps counted once), a "part" file is a meter inside the site and becomes a machine
column, and "off" is not used. Files are never added together into the total. When the
files themselves do not show how they relate, the user is asked.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import analysis, columns, quality
from .importer import Imported

ROLES = ("main", "part", "off")
_MINUTES = "__minutes"


@dataclass
class Source:
    id: int
    name: str
    data: Imported
    role: str | None = None  # the user's choice, if any


@dataclass
class Role:
    role: str  # one of ROLES, "ask" (which one is it?) or "pending" (the file has open questions)
    why: str


@dataclass
class Combined:
    data: Imported | None
    roles: dict[int, Role]
    questions: list[str]

    @property
    def ready(self) -> bool:
        return self.data is not None and not self.questions and self.data.ready


def readable(data: Imported) -> bool:
    return (
        data.total_column is not None and data.unit is not None and not data.questions
        and data.total_column in data.kw.columns
    )


def _says_total(source: Source) -> bool:
    return columns.is_total_name(Path(source.name).stem) or columns.is_total_name(source.data.total_column or "")


def _hourly_total(source: Source) -> pd.Series:
    series = analysis.hourly(source.data)[source.data.total_column].dropna()
    return series[~series.index.duplicated()]


def _plain(column: str) -> str:
    return " ".join(column.lower().split())


def _rank(source: Source) -> tuple:
    data = source.data
    covered = float(data.minutes.to_numpy()[data.kw[data.total_column].notna().to_numpy()].sum())
    return (not _says_total(source), -columns.score(data.total_column, data.unit), data.interval_minutes, -covered, source.id)


def assign(sources: list[Source]) -> dict[int, Role]:
    roles: dict[int, Role] = {}
    for source in sources:
        if source.role == "off":
            roles[source.id] = Role("off", "Your choice: not used.")
        elif not readable(source.data):
            roles[source.id] = Role("pending", "The file needs more information before it can be used.")
        elif source.role:
            roles[source.id] = Role(source.role, "Your choice.")

    mains = [s for s in sources if roles.get(s.id, Role("", "")).role == "main"]
    waiting = sorted((s for s in sources if s.id not in roles), key=_rank)
    if len(sources) == 1 and waiting:
        return {waiting[0].id: Role("main", "The only file with readings.")}

    series = [(_hourly_total(s), s) for s in mains]
    anchor = mains[0] if mains else None
    unsure_anchor = False
    for source in waiting:
        own = _hourly_total(source)
        if anchor is None:
            anchor = source
            roles[source.id] = Role("main", "Shows the whole site." if _says_total(source) else "The starting file.")
            series.append((own, source))
            continue
        main = pd.concat([values for values, _ in series])
        main = main[~main.index.duplicated()]
        common = own.index.intersection(main.index)
        if len(common) < 0.02 * max(len(own), 1):
            names = {_plain(s.data.total_column) for _, s in series}
            if _plain(source.data.total_column) in names:
                roles[source.id] = Role("main", "The same column for another period: the periods are placed one after the other.")
                series.append((own, source))
            else:
                roles[source.id] = Role("ask", "A different period and column name than the main file.")
            continue
        a, b = own.loc[common].to_numpy(), main.loc[common].to_numpy()
        if np.mean(np.abs(a - b) <= 0.01 * np.abs(b) + 0.05) >= 0.98:
            roles[source.id] = Role("main", f"The same readings as {anchor.name}: the overlap is counted once.")
            series.append((own, source))
        elif _says_total(anchor) and not _says_total(source):
            roles[source.id] = Role("part", "Different values for the same time, so it looks like a meter on one part of the site.")
        else:
            roles[source.id] = Role("ask", f"Different values than {anchor.name} for the same time.")
            unsure_anchor = unsure_anchor or not _says_total(anchor)

    # If nothing says which of two different meters is the whole site, ask about both.
    if unsure_anchor and anchor is not None and not anchor.role:
        roles[anchor.id] = Role("ask", "It is not clear which file shows the whole site.")
    return roles


def _unique(name: str, taken) -> str:
    while name in taken:
        name += " (2)"
    return name


def _join(mains: list[Source]) -> tuple[pd.DataFrame, str, int]:
    """The main files after one another; an hour that is already covered is not added again."""
    total = mains[0].data.total_column
    frames, taken, skipped = [], pd.DatetimeIndex([]), 0
    for source in mains:
        data = source.data
        frame = data.kw.rename(columns={data.total_column: total})
        frame[_MINUTES] = data.minutes.to_numpy()
        hours = frame.index.floor("h")
        fresh = ~hours.isin(taken)
        skipped += int((~fresh).sum())
        frames.append(frame[fresh])
        taken = taken.union(hours.unique())
    joined = pd.concat(frames).sort_index(kind="stable")
    order = [total, *[c for c in joined.columns if c not in (total, _MINUTES)], _MINUTES]
    return joined[order], total, skipped


def combine(sources: list[Source]) -> Combined:
    roles = assign(sources)
    questions: list[str] = []
    for source in sources:
        state = roles[source.id].role
        if state == "pending":
            questions += [f"{source.name}: {q}" for q in source.data.questions] or [
                f"{source.name}: choose a column and unit, or choose not to use the file."
            ]
        elif state == "ask":
            questions.append(
                f"{source.name}: is it the whole site, a meter on one part of it, or should the file not be used?"
            )

    mains = sorted((s for s in sources if roles[s.id].role == "main"), key=_rank)
    parts = [s for s in sources if roles[s.id].role == "part"]
    if not mains:
        if len(sources) == 1 and roles[sources[0].id].role == "pending":
            return Combined(sources[0].data, roles, [])  # its own questions are shown with it
        if sources and not questions:
            questions.append("Choose which file shows the use of the whole site.")
        return Combined(None, roles, questions)
    if len(mains) == 1 and not parts:
        return Combined(mains[0].data, roles, questions)

    frame, total, skipped = _join(mains)
    hours = frame.index.floor("h")
    for source in parts:
        data = source.data
        values = analysis.hourly(data)
        values = values[~values.index.duplicated()]
        stem = Path(source.name).stem[:50]
        for column in data.kw.columns:
            title = f"{stem} (kW)" if column == data.total_column else f"{stem}: {column}"
            frame[_unique(title, frame.columns)] = values[column].reindex(hours).to_numpy()

    minutes = frame.pop(_MINUTES)
    notes = [f"The readings are put together from {len(mains) + len(parts)} files."]
    if skipped:
        notes.append(f"{skipped} readings were in several files and are counted only once.")
    used = [*mains, *parts]
    checks = quality.check(
        frame, minutes, total,
        unreadable_times=sum(s.data.unreadable_times for s in used),
        identical_duplicates=sum(s.data.identical_duplicates for s in used),
        conflicting_duplicates=sum(s.data.conflicting_duplicates for s in mains),
    )
    anchor = mains[0].data
    combined = Imported(
        kw=frame,
        minutes=minutes,
        total_column=total,
        unit="kW",
        interval_minutes=int(minutes.mode().iloc[0]),
        mapping={**anchor.mapping, "unit": "kW", "machines": [c for c in frame.columns if c != total]},
        column_info=[],
        checks=checks,
        notes=notes,
    )
    return Combined(combined, roles, questions)
