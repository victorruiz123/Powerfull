"""Web API for the marketplace: tomorrow's suggested trades, and the person's yes or no."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import ai, analysis, grid_agent, localgrid
from .project import Project

NOTICE = (
    "The neighbouring companies, their power limits and the prices are invented for this demonstration. Trading "
    "power for real needs the grid company's agreement. Nothing is switched on or off and no money moves."
)


class DecideBody(BaseModel):
    id: str = Field(max_length=40)
    decision: Literal["accepted", "declined"] | None


class LimitBody(BaseModel):
    kw: float | None = Field(default=None, gt=0, le=1_000_000)


def _fingerprint(view: dict) -> str:
    """Changes when the suggestions do, so that old answers are never shown for new trades."""
    content = [view["date"], view["limit"]["kw"], view["suggestions"]]
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:16]


def router(project: Project, model: ai.Gemini, today=date.today) -> APIRouter:
    api = APIRouter(prefix="/api/market")

    def build() -> tuple[dict, dict]:
        """(what is calculated, what was saved for exactly these suggestions)."""
        data = project.data
        months = analysis.overview(data, project.tariff)["months"]
        saved = project.state.get("market") or {}
        view = localgrid.tomorrow(data, months, saved.get("limit"), today())
        fingerprint = _fingerprint(view)
        if saved.get("fingerprint") != fingerprint:
            saved = {"limit": saved.get("limit"), "fingerprint": fingerprint, "agent": None, "note": None, "decisions": {}}
        return view, saved

    def state() -> dict:
        with project.lock:
            if not project.files or not project.confirmed:
                return {"ready": False, "reason": None, "has_data": bool(project.files)}
            try:
                view, saved = build()
            except ValueError as error:
                return {"ready": False, "reason": str(error), "has_data": True}
        reviewed = saved["agent"]
        for trade in view["suggestions"]:
            said = (reviewed or {}).get(trade["id"])
            by_ai = bool(said and said["reason"])
            trade["reason"] = said["reason"] if by_ai else grid_agent.program_reason(trade, view["limit"]["kw"])
            trade["by"] = "ai" if by_ai else "program"
            trade["recommend"] = said["recommend"] if by_ai else True  # no advice without a reason to show for it
            trade["decision"] = saved["decisions"].get(trade["id"])
        # Company data goes to the AI without a further click only after it has been used for the report,
        # where the same thing was said. Otherwise the person asks for it.
        used_ai = bool((project.state["interview"] or {}).get("ai"))
        if reviewed is not None:
            agent = "ai"
        elif not model.enabled or not view["suggestions"] or saved["note"]:
            agent = "off"
        else:
            agent = "pending" if used_ai else "ask"
        return {"ready": True, **view, "agent": agent, "ai_enabled": model.enabled, "note": saved["note"], "notice": NOTICE}

    def current() -> tuple[dict, dict]:
        if not project.files or not project.confirmed:
            raise ValueError("Upload your data and approve how it was read first.")
        return build()

    def keep(saved: dict) -> None:
        project.state["market"] = saved
        project.save()

    @api.get("")
    def get():
        return state()

    @api.post("/agent")
    def agent():
        """Let the AI agent look over the suggestions. Sends the forecast and the trades to Google Gemini."""
        with project.lock:
            view, saved = current()
            if saved["agent"] is not None or not view["suggestions"]:
                return state()
            version = project.version
        try:
            reviewed, note = grid_agent.review(model, view), None
        except ai.AIUnavailable as error:
            reviewed, note = None, f"The AI agent could not be reached ({error}). The suggestions are calculated all the same."
        with project.lock:
            if project.version == version:
                _, saved = current()
                if saved["fingerprint"] == _fingerprint(view):
                    keep({**saved, "agent": reviewed, "note": note})
        return state()

    @api.post("/decide")
    def decide(body: DecideBody):
        with project.lock:
            view, saved = current()
            if body.id not in {t["id"] for t in view["suggestions"]}:
                raise HTTPException(409, "That suggestion has changed. The page now shows the current ones.")
            decisions = {**saved["decisions"], body.id: body.decision}
            keep({**saved, "decisions": {k: v for k, v in decisions.items() if v}})
        return state()

    @api.post("/limit")
    def limit(body: LimitBody):
        with project.lock:
            _, saved = current()
            keep({**saved, "limit": body.kw, "fingerprint": None, "note": None})
        return state()

    return api
