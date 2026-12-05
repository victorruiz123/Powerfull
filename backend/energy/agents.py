"""A team of agents that writes the report. Each is one call to the language model with its own job.

1. At the same time: three analysts (peaks, contract, operation) and the measures engineer.
2. The safety reviewer tries every measure against the company's requirements.
3. The editor summarises and says what to do first.

The program does all the arithmetic. An agent can only point at the material (by id) and
at measures, and what it says is checked here before it reaches the report.
"""
from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor

from . import ai
from .documents import numbers_in
from .quality import number

log = logging.getLogger(__name__)

ROSTER = {  # id: name, task (shown to the user)
    "peaks": ("Peak analyst", "Finds when and why your power peaks happen"),
    "contract": ("Contract adviser", "Goes through the power fee and the grid contract"),
    "operation": ("Operations analyst", "Looks at what runs when no one is working, and what control or a battery would need"),
    "measures": ("Action engineer", "Works out what can be moved or limited. The program calculates the effect."),
    "safety": ("Safety reviewer", "Checks every action against your requirements and your production"),
    "editor": ("Report editor", "Sums up and picks what to do first"),
}

FOCUS = {
    "peaks": "when and why the power peaks happen: which loads build them up, what starts at the same time, which days "
             "and months stand out, and how short-lived the peaks are.",
    "contract": "the power fee and the grid contract: how the fee is calculated, subscribed power against actual peaks, "
                "overruns, and what the company should check or raise with the grid operator. Assume nothing about the "
                "contract that is not in the material. If there is neither an invoice nor a contract in the material, "
                "say what is needed. Never promise that the terms can be changed.",
    "operation": "use when no one is working (nights and weekends), equipment that may be left on needlessly or be "
                 "leaking, and what a load limiter (control that holds the peak under a ceiling) or a battery would have "
                 "to cope with. Keep energy (kWh), which affects the energy cost, apart from power (kW), which affects "
                 "the power fee. Name no prices and no suppliers.",
}
TITLES = {"peaks": "an analyst of power peaks", "contract": "an adviser on grid contracts", "operation": "an operations analyst"}
OTHERS = {  # what a colleague writes about, so that the report does not say things three times
    "peaks": "subscribed power, overruns, the grid contract or use at nights and weekends",
    "contract": "which machines create the peaks, or use at nights and weekends",
    "operation": "subscribed power, overruns, the grid contract or why the peaks happen",
}

_TEXT = {"type": "string"}
_TEXTS = {"type": "array", "items": _TEXT}


def _object(properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


FINDINGS_SCHEMA = _object({
    "findings": {"type": "array", "items": _object({"title": _TEXT, "text": _TEXT, "evidence": _TEXTS})},
    "open_questions": _TEXTS,
})
REVIEW_SCHEMA = _object({
    "reviews": {"type": "array", "items": _object({
        "measure": _TEXT,
        "verdict": {"type": "string", "enum": ["ok", "check", "stop"]},
        "reason": _TEXT,
        "evidence": _TEXTS,
    })},
})
EDITOR_SCHEMA = _object({
    "summary": _TEXT,
    "now": _TEXTS,
    "plan": _TEXTS,
    "investigate": _TEXTS,
    "followup": _TEXTS,
})


def analyst_system(key: str) -> str:
    return f"""You are {TITLES[key]} in a team writing a report about the company's power peaks. {ai._COMMON}

Your part of the report is {FOCUS[key]}

Rules
- At most 4 conclusions, the most important first. Each conclusion has a short heading and 1 to 3 sentences on what the material shows and what it means for the company.
- evidence: the id numbers of what in the material the conclusion builds on. A conclusion without support is left out.
- Use only figures that are in the material, and do not calculate new ones. Never estimate amounts of money or savings.
- Do not propose how individual loads should be moved in time. Another part of the team does that.
- Stick to your part. Do not bring up {OTHERS[key]}: others in the team write about that.
- open_questions: at most 2 things the company needs to find out for your part. An empty list if nothing is missing."""


SAFETY_SYSTEM = f"""You review safety and operations in a team writing a report about the company's power peaks. {ai._COMMON}

You get the material and ACTIONS that a colleague has proposed. Test every action against the company's requirements, production and answers.
- verdict "stop": the action breaks an expressed requirement or answer. Give its id in evidence.
- verdict "check": it will probably work, but something has to be checked or made a condition first.
- verdict "ok": nothing in the material stands in its way.
- reason: one or two sentences. Never invent requirements. Also think of staff, quality, deliveries and fire safety when running unattended.
- measure: the action's id, for example "m1". Judge every action once."""

EDITOR_SYSTEM = f"""You are the editor of a report about the company's power peaks. {ai._COMMON}

You get the material, CONCLUSIONS from the analysts and RESULTS that the program has calculated for the actions.
- summary: 3 to 5 sentences to a company manager: where the peaks come from, what should be done first and what it is expected to give. Amounts of money and kW may only be mentioned if they are in RESULTS or the material. Call them estimates.
- now: ids of actions that can be done straight away through routines or settings. plan: those needing planning, control equipment or smaller works. investigate: those needing investigation or investment, or that cannot be calculated. Each action in at most one list, the most important first.
- followup: 3 to 5 short, concrete points on how the company checks that it works: what is measured, when and by which role. No new figures."""


# --- checking what the agents say ----------------------------------------------------

# a figure: "12,500", "12 500", "80.5" or "80,5"
_NUMBER = r"(?<![\d.,])(\d{1,3}(?:[,   ]\d{3})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)?)"
_SCALE = r"(?:\s*(k\b|thousand\b|million\b))?"
_SCALES = {"k": 1e3, "thousand": 1e3, "million": 1e6, "tkr": 1e3, "ksek": 1e3, "mkr": 1e6, "msek": 1e6}
_MONEY_UNITS = r"%|percent\b|per cent\b|kronor\b|kr\b|sek\b|tkr\b|ksek\b|mkr\b|msek\b"
_UNITS = _MONEY_UNITS + r"|kwh|mwh|kw\b|kilowatt"


def _figures(units: str) -> re.Pattern:
    """An amount with its unit, with the currency before ("SEK 12,000") or after ("12,000 kr")."""
    return re.compile(rf"\b(?:sek|kr)\s*{_NUMBER}{_SCALE}|{_NUMBER}{_SCALE}\s*({units})", re.IGNORECASE)


_MONEY = _figures(_MONEY_UNITS)
_MEASURED = _figures(_UNITS)


def _amount(written: str) -> float:
    """Commas group thousands in English; a lone comma before one or two digits is a decimal."""
    s = re.sub(r"[   ]", "", written)
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", s):
        return float(s.replace(",", ""))
    if "," in s and "." in s:  # "1.234,5"
        return float(s.replace(".", "").replace(",", "."))
    return float(s.replace(",", "."))


def _amounts(sentence: str, pattern: re.Pattern) -> list[float]:
    out = []
    for before, scale_before, after, scale_after, unit in (m.groups() for m in pattern.finditer(sentence)):
        value = _amount(before or after)
        scale = (scale_before or scale_after or unit or "").lower()
        out.append(value * _SCALES.get(scale, 1))
    return out


def grounded(text: str, allowed: list[float], pattern: re.Pattern = _MEASURED) -> str:
    """The sentences whose amounts are all found in the material. The rest are left out."""
    kept = []
    for sentence in re.split(r"(?<=[.!?])(?<!approx\.)(?<!e\.g\.)(?<!i\.e\.)\s+(?=[A-ZÅÄÖ])", text.strip()):
        values = _amounts(sentence, pattern)
        if all(any(abs(value - known) <= max(1.0, 0.03 * abs(known)) for known in allowed) for value in values):
            kept.append(sentence)
        else:
            log.info("Left out a sentence with a figure that is not in the material")
    return " ".join(kept)


def _findings(raw, known: set[str], allowed: list[float]) -> list[dict]:
    out: list[dict] = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        title = grounded(str(item.get("title", "")).strip()[:140], allowed)
        text = grounded(str(item.get("text", "")).strip()[:900], allowed)
        evidence = list(dict.fromkeys(e.strip() for e in ai._texts(item.get("evidence")) if e.strip() in known))
        if title and text and evidence:
            out.append({"title": title, "text": text, "evidence": evidence})
        if len(out) == 4:
            break
    return out


def review(measures: list[dict], raw, binding: set[str], allowed: list[float]) -> None:
    """Put the safety reviewer's verdicts on the measures.

    A measure is taken out only when the reviewer points at a requirement, a stated
    way of working or the user's own answer. Otherwise the remark is shown with it.
    """
    by_id = {m["id"]: m for m in measures}
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        measure = by_id.get(str(item.get("measure", "")).strip())
        verdict = item.get("verdict")
        if measure is None or verdict not in ("ok", "check", "stop"):
            continue
        reason = grounded(str(item.get("reason", "")).strip()[:600], allowed, _MONEY)
        evidence = [e for e in ai._texts(item.get("evidence")) if e in binding]
        if verdict == "stop" and (not evidence or not reason):
            verdict = "check"
        measure["review"] = {"verdict": verdict, "reason": reason}
        if verdict != "ok":
            measure["evidence"] = list(dict.fromkeys([*measure["evidence"], *evidence]))
        measure["rejected"] = verdict == "stop"


def _group(measure: dict) -> str:
    if measure["type"] == "advice":
        return "investigate"
    return {"low": "now", "medium": "plan", "high": "investigate"}.get(measure.get("effort"), "plan")


def actions(measures: list[dict], reply: dict | None) -> dict:
    """Every measure that was not taken out, once, in the editor's order and groups.

    Advice the program cannot calculate is always something to look into first.
    """
    wanted = {m["id"]: m for m in measures if not m.get("rejected")}
    out: dict[str, list[str]] = {"now": [], "plan": [], "investigate": []}
    for group in out:
        for key in ai._texts((reply or {}).get(group)):
            if key in wanted and (group == "investigate" or wanted[key]["type"] != "advice"):
                out[group].append(key)
                del wanted[key]
    for key, measure in wanted.items():
        out[_group(measure)].append(key)
    return out


# --- what the later agents are shown ---------------------------------------------------

def _describe(measure: dict) -> dict:
    kind = {"shift": "move", "reduce": "remove", "advice": "advice"}[measure["type"]]
    return {
        "id": measure["id"], "title": measure["title"], "type": kind, "equipment": measure.get("equipment"),
        "not_running_during_hours": measure["block"], "moved_to_hours": measure["move"],
        "may_keep_drawing_kw": measure.get("keep_kw"), "days": measure["days"],
        "why": measure["why"], "how": measure["how"],
    }


def _results(measures: list[dict], price, chosen: list[str], total: dict) -> str:
    lines = []
    for measure in measures:
        if measure.get("rejected"):
            effect = f"taken out by the safety review: {measure['review']['reason']}"
        elif measure["type"] == "advice":
            effect = "cannot be calculated"
        else:
            result = price(measure)
            effect = (f"estimated saving SEK {number(round(result['annual_saving_sek'], -2))} per year, billed peak "
                      f"on average {number(round(result['avg_peak_cut_kw']))} kW lower per month")
        lines.append(f"{measure['id']} {measure['title']} (effort: {measure.get('effort') or 'unknown'}): {effect}")
    lines.append(
        f"Together ({', '.join(chosen) or 'none'}): estimated saving SEK "
        f"{number(round(total['annual_saving_sek'], -2))} per year, billed peak on average "
        f"{number(round(total['avg_peak_cut_kw']))} kW lower per month."
    )
    if chosen:
        lines.append(
            "If the actions are missed on a single day each month, the day with the highest use, the saving becomes "
            f"SEK {number(round(total['annual_saving_missed_sek'], -2))} per year."
        )
    return "\n".join(lines)


# --- the team ------------------------------------------------------------------------

def run(
    model: ai.Gemini, *, summary: str, observations: list[dict], facts: list[dict], answers: list[tuple[str, str]],
    feedback: list[str], machines: list[str], peak_kw: float, outcomes: list[str], price, choose,
) -> dict:
    """The whole report. `price(measure)` and `choose(measures)` are the program's calculations.

    `choose` returns (ids that lower the bill together, the evaluation of them).
    Raises AIUnavailable if the measures engineer cannot be reached; other agents may
    fail on their own, and the report says so.
    """
    material = f"{ai.underlag(summary, observations, facts)}\n\nANSWERS:\n{ai.said(answers, feedback)}"
    spoken = [*answers, *(("", f) for f in feedback)]
    known = {o["id"] for o in observations} | {f["id"] for f in facts} | {f"A{i}" for i in range(1, len(spoken) + 1)}
    allowed = numbers_in(material)
    status: dict[str, str | None] = {}
    if model.enabled:
        model.client  # made once, before the agents share it

    def ask(key: str, system: str, content: str, schema: dict) -> dict | None:
        try:
            reply = model.ask_json(system, content, schema, thinking="low")
        except ai.AIUnavailable as error:
            status[key] = str(error)
            return None
        status[key] = None
        return reply

    with ThreadPoolExecutor(max_workers=4) as pool:
        engineer = pool.submit(ai.make_plan, model, summary, answers, feedback, machines, peak_kw, outcomes, observations, facts)
        jobs = {key: pool.submit(ask, key, analyst_system(key), material, FINDINGS_SCHEMA) for key in FOCUS}
        plan = engineer.result()
    status["measures"] = None

    findings: dict[str, list[dict]] = {}
    questions = list(plan["open_questions"])
    for key, job in jobs.items():
        reply = job.result() or {}
        findings[key] = _findings(reply.get("findings"), known, allowed)
        questions += ai._texts(reply.get("open_questions"))[:2]

    measures = plan["measures"]
    plan["summary"] = grounded(plan["summary"], allowed, _MONEY)
    for measure in measures:
        measure["why"] = grounded(measure["why"], allowed, _MONEY)

    if measures:
        listed = json.dumps([_describe(m) for m in measures], ensure_ascii=False)
        reply = ask("safety", SAFETY_SYSTEM, f"{material}\n\nACTIONS:\n{listed}", REVIEW_SCHEMA)
        binding = {f["id"] for f in facts if f["category"] in ("constraint", "operation")}
        binding |= {f"A{i}" for i in range(1, len(spoken) + 1)}
        review(measures, (reply or {}).get("reviews"), binding, allowed)

    chosen, total = choose([m for m in measures if not m.get("rejected")])
    results = _results(measures, price, chosen, total)
    told = "\n".join(f"- {f['title']}: {f['text']}" for key in FOCUS for f in findings[key]) or "None."
    reply = ask("editor", EDITOR_SYSTEM, f"{material}\n\nCONCLUSIONS:\n{told}\n\nRESULTS:\n{results}", EDITOR_SCHEMA)
    final = allowed + numbers_in(results)
    if reply:
        plan["summary"] = grounded(str(reply.get("summary", "")).strip()[:1500], final) or plan["summary"]

    plan.update(
        open_questions=list(dict.fromkeys(questions))[:6],
        findings=findings,
        actions=actions(measures, reply),
        followup=[s for s in (grounded(t, final) for t in ai._texts((reply or {}).get("followup"))) if s][:5],
        agents=[
            {"id": key, "name": name, "task": task, "ok": status.get(key) is None, "ran": key in status,
             "note": status.get(key)}
            for key, (name, task) in ROSTER.items()
        ],
    )
    return plan
