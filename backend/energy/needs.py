"""What the company should add so that more can be calculated.

Worked out from what is actually in the material, never by the language model.
"""
from __future__ import annotations

from .quality import number

UNMETERED_SHARE = 0.5  # of the highest hour, before the rest is worth asking about


def data_needs(overview: dict, measures: list[dict], own_fee: bool, fee: float) -> list[dict]:
    """The most useful first. `measures` is the current proposal, or empty before there is one."""
    out: list[dict] = []

    def add(key: str, title: str, text: str, upload: bool = True) -> None:
        out.append({"id": key, "title": title, "text": text, "upload": upload})

    unpowered = [m for m in measures if m.get("planned") and m["type"] == "advice" and not m.get("rejected")]
    names = ", ".join(dict.fromkeys(m.get("equipment") or m["title"] for m in unpowered))

    if not overview["machines"]:
        text = (
            "Your files only have readings for the whole site, not for any single machine. Upload hourly or 15-minute "
            "readings per machine for the same period, and we can calculate what a change to that machine would save."
        )
        if names:
            text += f" Power is currently missing for: {names}. If you have no meter, you can type the power next to the action."
        add("machines", "Readings for your largest machines", text)
    elif unpowered:
        add("power", "The power of a few loads",
            f"We do not know how many kW these draw: {names}. Upload readings, or type the power next to the action.")

    top = overview["top_hours"][0] if overview["top_hours"] else None
    if overview["machines"] and top and top["unmetered_kw"] is not None and top["unmetered_kw"] > UNMETERED_SHARE * top["kw"]:
        add("unmetered", "What uses power without its own meter",
            f"At your highest peak, {number(round(top['unmetered_kw']))} of {number(round(top['kw']))} kW has no meter of its own. "
            "If you have readings or a power list for, say, ventilation, cooling or charging, add them.")

    if not own_fee:
        add("fee", "Your own power fee",
            f"We currently assume SEK {fee:g} per kW and month. Upload a grid invoice, or "
            "enter your own figures under Questions.")

    months = overview["full_months"]
    if months < 12:
        add("year", "A full year of readings",
            f"Your files hold {months} {'full month' if months == 1 else 'full months'}. Yearly amounts are scaled up from "
            "them and miss differences between the seasons.")
    return out
