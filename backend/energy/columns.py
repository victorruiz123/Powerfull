"""What does each column contain? Names (Swedish and English), units and values.

The consumption column is chosen by what the column is called, never by how large
its numbers are. If the names do not settle it, the user is asked.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

UNITS = ("kWh", "MWh", "Wh", "kW", "MW", "W")
ENERGY_UNITS = ("kWh", "MWh", "Wh")  # energy used during the interval; the others are mean power
_ENERGY_SCALE = {"kWh": 1.0, "MWh": 1000.0, "Wh": 0.001}  # to kWh
_POWER_SCALE = {"kW": 1.0, "MW": 1000.0, "W": 0.001}  # to kW

_UNIT_PATTERNS = (
    # Swedish "kilowattimme" shares a t between "watt" and "timme"
    ("MWh", r"mwh|megawatt?[\s-]*(t?imm|hour)"),
    ("kWh", r"kwh|kilowatt?[\s-]*(t?imm|hour)"),
    ("Wh", r"(?<![a-zåäö])wh(?![a-zåäö])|(?<![a-zåäö])watt?[\s-]*(t?imm|hour)"),
    ("MW", r"(?<![a-zåäö])mw(?![a-zåäö])|megawatt(?!t?[\s-]*(t?imm|hour))"),
    ("kW", r"kw(?![a-zåäö])|kilowatt(?!t?[\s-]*(t?imm|hour))"),
)


def unit_of(text: str) -> str | None:
    """The unit written in a column name or a units cell, if exactly one is written."""
    low = text.lower()
    if re.search(r"kwh\s*/\s*h(?![a-zåäö])", low):  # energy per hour is mean power
        return "kW"
    if re.search(r"mwh\s*/\s*h(?![a-zåäö])", low):
        return "MW"
    found = {unit for unit, pattern in _UNIT_PATTERNS if re.search(pattern, low)}
    if not found and re.search(r"[(\[]\s*W\s*[)\]]|(?<=[_ ])W$|^W$", text.strip()):
        found = {"W"}
    return found.pop() if len(found) == 1 else None


def to_kw(values: pd.Series, unit: str, minutes: pd.Series) -> pd.Series:
    """Mean power over each interval. Energy is divided by the interval's own length."""
    if unit in _POWER_SCALE:
        return values * _POWER_SCALE[unit]
    return values * _ENERGY_SCALE[unit] * 60.0 / minutes


# (key, Swedish name, pattern, always). With always=False the rule only applies when
# the column name has no power or energy unit.
_EXCLUSIONS = (
    ("counter", "en tidräknare, till exempel sekunder sedan midnatt",
     r"\bnsm\b|(second|minute|sekund|minut)\w* (since|from|after|sedan|efter|från) (midni\w*|midnatt)|\bmidnight\b|\bmidnatt\b|\bepoch\b|\bunix\b|time ?stamp|tidsstämpel", True),
    ("reactive", "reaktiv effekt eller energi", r"reactiv|reaktiv|[km]var(h)?\b|\bvarh\b|blind ?(effekt|energi)", True),
    ("apparent", "skenbar effekt", r"apparent|skenbar|\b[km]va(h)?\b", True),
    ("power_factor", "effektfaktor", r"power ?factor|effekt ?faktor|cos ?(phi|fi|φ)|\bcos\b|\bpf\b|tan ?(phi|fi|φ)", True),
    ("emissions", "koldioxidutsläpp", r"\bco ?2|\btco2|koldioxid|utsläpp|emission|carbon|\bghg\b|klimatpåverkan", True),
    ("temperature", "temperatur", r"temperatur|\btemp\b|°c|celsius|\bgrader\b", True),
    ("weather", "väderdata", r"humidity|luftfukt|\bwind\b|\bvind\b|nederbörd|precipitation|väder|weather|irradian|solinstrål", True),
    ("production", "egen elproduktion eller export till nätet",
     r"solel|solcell|solprod|solar|\bsol\b|\bpv\b|export|inmatning|inmatad|generation|generated|elproduktion", True),
    ("price", "pris eller kostnad", r"pris|price|kostnad|\bcost|belopp|amount|\bsek\b|\beur\b|\busd\b|\bkr\b|\böre\b|tariff|avgift", False),
    ("electrical", "spänning, strömstyrka eller frekvens", r"volt|spänning|\bström\b|\bcurrent\b|ampere|\bamps?\b|frekvens|frequency|\bhz\b", False),
    ("identifier", "ett id-nummer", r"\bid\b|anläggnings ?(id|nr|nummer)|mätpunkt|mätar ?(id|nr|nummer)|meter ?(id|no|number)|serial|serienummer|\bgsrn\b|\bean\b|kund ?(id|nr|nummer)", False),
    ("status", "status eller kategori", r"status|kvalitet|quality|load ?type|\btype\b|\btyp\b|flag|kommentar|comment", False),
    ("ratio", "andel eller procent", r"%|percent|procent|\bandel\b|\bratio\b|verkningsgrad|utnyttjande", False),
    ("quantity", "en annan storhet (antal, volym, tryck …)",
     r"\bantal\b|\bcount\b|styck|tonnage|\bm3\b|volym|volume|flöde|\bflow\b|\btryck\b|pressure|\brpm\b|varvtal|drifttid|runtime", False),
)
_CALENDAR = re.compile(
    r"(år|månad|vecka|veckodag|dag|dygn|timme|tim|kvart|hour|day|week|month|year|quarter|weekday|day of week|day of the week"
    r"|week ?status|day ?type|dagtyp|helg|helgdag|weekend|holiday)( nr| nummer)?"
)
# These can never be used as consumption, even if the user asks for it.
HARD = {"counter", "register", "reactive", "apparent", "power_factor", "emissions", "temperature"}

_TOTAL_WORDS = r"total|totalt|\bsumma\b|\bsum\b|huvud|\bmain\b|\bgrid\b|\bnät|elnät|inkommande|incom|facility|\bsite\b|anläggning|\bhela\b|aggregate|overall"
_USE_WORDS = r"usage|consum|förbruk|uttag|\bimport\b|\bload\b|demand|energy|energi|elanvändning|\bel\b|effekt|power|\baktiv|\bactive|mätvärde|värde|\bvalue\b|konsumtion"


def _words(name: str) -> str:
    return " ".join(re.sub(r"[^0-9a-zåäöéü%°φ]+", " ", name.lower()).split())


def excluded_by_name(name: str, unit: str | None) -> tuple[str, str] | None:
    """(category, Swedish description) if the name says this is not electricity consumption."""
    words = _words(name)
    for key, label, pattern, always in _EXCLUSIONS:
        if (always or unit is None) and re.search(pattern, words):
            return key, label
    if unit is None and _CALENDAR.fullmatch(words):
        return "calendar", "en kalenderuppgift"
    return None


def excluded_by_values(values: pd.Series, stamps: pd.Series, unit: str | None) -> tuple[str, str] | None:
    """Catches counters whatever they are called. `values` and `stamps` are in time order."""
    present = values.dropna()
    if len(present) < 100:
        return None
    if unit is None:
        when = stamps[present.index]
        seconds = when.dt.hour * 3600 + when.dt.minute * 60 + when.dt.second
        clocks = (
            seconds, when.dt.hour * 60 + when.dt.minute, when.dt.hour, when.dt.hour + 1, when.dt.minute,
            when.dt.day, when.dt.month, when.dt.year, when.dt.day_of_week, when.dt.day_of_week + 1,
        )
        for clock in clocks:
            if (np.abs(present.to_numpy() - clock.to_numpy(dtype=float)) < 0.5).mean() >= 0.95:
                return "counter", "en tidräknare (värdena följer klockan eller kalendern)"
    steps = present.diff().dropna()
    if (steps >= -1e-9).mean() >= 0.995 and present.iloc[-1] > present.iloc[0] and present.nunique() > 50:
        return "register", "en mätarställning som bara ökar, inte förbrukning per mätperiod"
    return None


def is_total_name(name: str) -> bool:
    return bool(re.search(_TOTAL_WORDS, _words(name)))


def score(name: str, unit: str | None) -> int:
    """How much the name says "this is the whole site's electricity consumption"."""
    return 4 * is_total_name(name) + 3 * bool(re.search(_USE_WORDS, _words(name))) + 2 * (unit is not None)


def choose_total(scores: dict[str, int]) -> str | None:
    """The column to use, or None when the names do not settle it."""
    if not scores:
        return None
    ranked = sorted(scores, key=scores.get, reverse=True)
    if len(ranked) == 1:
        return ranked[0]
    first, second = ranked[0], ranked[1]
    return first if scores[first] >= 2 and scores[first] > scores[second] else None
