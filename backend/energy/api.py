"""Local web API. No login: it is meant to listen on 127.0.0.1 only."""
from __future__ import annotations

import json
import math
from datetime import date

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import agents, ai, analysis, config, documents, importer, insights, interpret, localgrid, market_api, needs
from .project import Project

DATA_NOTICE = (
    "When you use the AI, a summary of your electricity use (peaks, averages, machine names), the facts from your "
    "documents and your answers are sent to Google Gemini. The meter files are not sent. The report is written by "
    "several AI agents, so one proposal is six requests."
)
# plan fields an older save does not have
NO_REPORT = {"findings": {}, "actions": {"now": [], "plan": [], "investigate": []}, "followup": [], "agents": []}
DOCUMENT_NOTICE = (
    "This sends the contents of the documents, pictures and scanned pages (and heading lines or extra sheets in meter "
    "files) to Google Gemini. Remove anything that must not leave the company first, and check Google's terms for "
    "your key."
)
CLAUDE_NOTICE = "Column names and a few example values are sent to Anthropic. Claude calculates nothing and changes nothing itself."
EXAMPLE_FEE = 97.0  # Ellevio L04L 2027


def clean(value):
    """JSON has no NaN."""
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, float):
        return float(value) if math.isfinite(value) else None
    return value


class TariffBody(BaseModel):
    fee: float = Field(ge=0, le=10_000)
    basis: str
    window: str
    own: bool | None = None


class MappingBody(BaseModel):
    """Only the fields that are sent are changed; null means "detect it again"."""

    sheet: str | None = Field(default=None, max_length=200)
    time_column: str | None = Field(default=None, max_length=200)
    total_column: str | None = Field(default=None, max_length=200)
    unit: str | None = Field(default=None, max_length=8)
    machines: list[str] | None = Field(default=None, max_length=60)
    label: str | None = Field(default=None, max_length=8)
    date_order: str | None = Field(default=None, max_length=8)


    role: str | None = Field(default=None, max_length=8)


class ConsentBody(BaseModel):
    consent: bool


class FactBody(BaseModel):
    id: str = Field(max_length=20)
    use: bool


class ConfirmBody(BaseModel):
    location: str = Field(max_length=10)


class PlanBody(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict, max_length=20)
    feedback: str = Field(default="", max_length=2000)


class SelectBody(BaseModel):
    selected: list[str] = Field(max_length=20)


class AnswersBody(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict, max_length=20)


class PowerBody(BaseModel):
    id: str = Field(max_length=10)
    kw: float = Field(gt=0, le=1_000_000)


def outcome(measure: dict, result: dict) -> str:
    """One line telling the model how the calculation judged an earlier measure."""
    saving = result["annual_saving_sek"]
    verdict = "lowered the cost" if saving >= 500 else "CREATED A NEW PEAK" if saving <= -500 else "gave no noticeable gain"
    window = f"blocked {measure['block']}" + (f", moved to {measure['move']}" if measure["move"] else "")
    return f"{measure['title']} ({window}): {verdict}"


def countable(measures: list[dict]) -> list[dict]:
    """The measures that may be calculated into a total: not advice, not taken out for safety."""
    return [m for m in measures if m["type"] != "advice" and not m.get("rejected")]


def assumptions(saved: dict) -> list[str]:
    """What must be said next to every amount of money."""
    out = []
    if saved["location"] != "se":
        where = "the site is not in Sweden" if saved["location"] == "other" else "we do not know that the site is in Sweden"
        out.append(f"Hypothetical Swedish scenario: {where}. The amounts in SEK show what the peaks would cost with a "
                   "Swedish power fee, not what the company pays.")
    if not saved["own_fee"]:
        fee = saved["tariff"]["fee"]
        source = " (an example from Ellevio L04L 2027)" if fee == EXAMPLE_FEE else ""
        out.append(f"The power fee is an assumption: SEK {fee:g} per kW and month{source}, not taken from your invoice.")
    return out


def create_app(project: Project | None = None, model: ai.Gemini | None = None, claude: interpret.Claude | None = None,
               today=date.today) -> FastAPI:
    app = FastAPI(title="Powerfull", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    project = project or Project()
    model = model or ai.Gemini()
    claude = claude or interpret.Claude()

    # Refuse other host names (DNS rebinding). Writes need a content type that a web page on
    # another site cannot send without permission, which stops cross-site requests.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def protect_writes(request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            kind = request.headers.get("content-type", "")
            if not kind.startswith(("application/json", "application/octet-stream")):
                return JSONResponse({"detail": "Wrong Content-Type"}, status_code=415)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def invalid(_: Request, error: ValueError):
        return JSONResponse({"detail": str(error)}, status_code=422)

    def need_data() -> importer.Imported:
        if not project.files:
            raise ValueError("Upload data first")
        return project.data

    def need_confirmed() -> importer.Imported:
        """Nothing is analysed until the user has approved how the files were read."""
        data = need_data()
        if not project.confirmed:
            raise ValueError("Check and approve how the file was read first.")
        return data

    def facts(data: importer.Imported):
        tariff = project.tariff
        total = analysis.hourly(data)[data.total_column]
        return analysis.overview(data, tariff), analysis.levels(total, tariff)

    def material(data: importer.Imported):
        """Everything the model is given about the company."""
        overview, levels = facts(data)
        saved = project.state
        context = {
            "site_location": {"se": "Sweden", "other": "not in Sweden"}.get(saved["location"], "unknown"),
            "power_fee_is_an_assumption": not saved["own_fee"],
        }
        summary = ai.summary(overview, levels, saved["tariff"], context)
        used = project.used_facts()
        observations = analysis.observations(overview, levels)
        observations += insights.observations(insights.build(data, project.tariff), len(observations) + 1)
        ceiling = insights.subscription(overview["months"], used)
        if ceiling:
            observations.append(insights.subscription_observation(ceiling, len(observations) + 1))
        shared = localgrid.observation(data, len(observations) + 1)
        if shared:
            observations.append(shared)
        return overview, summary, observations, used

    def reading(data: importer.Imported, suggestion: dict | None) -> dict:
        """How one measurement file was read, for the user to check."""
        has_values = data.total_column in data.kw.columns and data.kw[data.total_column].notna().any()
        return {
            "mapping": data.mapping,
            "columns": data.column_info,
            "time_columns": data.time_columns,
            "sheets": data.sheets,
            "units": list(importer.UNITS),
            "questions": data.questions,
            "notes": data.notes,
            "label_why": data.label_why,
            "preview": data.preview,
            "interval_minutes": data.interval_minutes,
            "stats": analysis.measurement_stats(data) if has_values else None,
            "suggestion": suggestion,
        }

    def file_state(entry: dict, unread: dict) -> dict:
        parsed = project.parsed[entry["id"]]
        role = project.combined.roles.get(entry["id"])
        document = entry["document"]
        return {
            "id": entry["id"],
            "name": entry["name"],
            "origin": entry["origin"],
            "size": entry["size"],
            "kind": parsed.kind,
            "note": parsed.note,
            "role": role.role if role else None,
            "role_why": role.why if role else None,
            "unread": entry["id"] in unread,
            "document": None if document is None else {
                "type": document["type"], "about_company": document["about_company"],
                "summary": document["summary"], "facts": len(document["facts"]),
            },
            "reading": None if parsed.data is None else reading(parsed.data, entry["suggestion"]),
        }

    def combined_state() -> dict | None:
        combined, data = project.combined, project.data
        if data is None and not combined.questions:
            return None
        has_values = data is not None and data.total_column in data.kw.columns and data.kw[data.total_column].notna().any()
        return {
            "ready": combined.ready,
            "questions": combined.questions or (data.questions if data else []),
            "checks": data.checks if data else [],
            "notes": data.notes if data else [],
            "total_column": data.total_column if data else None,
            "unit": data.unit if data else None,
            "interval_minutes": data.interval_minutes if data else None,
            "stats": analysis.measurement_stats(data) if has_values else None,
            "files": sum(r.role in ("main", "part") for r in combined.roles.values()),
        }

    def state() -> dict:
        with project.lock:
            saved = project.state
            fact_list = project.facts()
            source = next((f for f in fact_list if f["id"] == saved["tariff_source"]), None)
            payload = {
                "ai": {"enabled": model.enabled, "model": model.model if model.enabled else None, "notice": DATA_NOTICE,
                       "document_notice": DOCUMENT_NOTICE},
                "claude": {"enabled": claude.enabled, "model": claude.model if claude.enabled else None, "notice": CLAUDE_NOTICE},
                "tariff": saved["tariff"],
                "own_fee": saved["own_fee"],
                "tariff_source": None if source is None else {"file": source["file"], "quote": source["quote"]},
                "assumptions": assumptions(saved),
                "problems": saved["problems"],
                "data": None,
                "interview": saved["interview"],
                "answers": saved["answers"],
                "feedback": saved["feedback"],
                "plan": None,
                "needs": [],  # what to add so that more can be calculated
                "insights": None,
                "subscription": None,
                "local_grid": None,  # your usual day next to the neighbours'
            }
            if not project.files:
                return payload
            unread = project.unread()
            payload["data"] = {
                "source": saved["source"],
                "confirmed": project.confirmed,
                "location": saved["location"],
                "suggested_location": project.suggested_location(),
                "files": [file_state(entry, unread) for entry in project.files],
                "unread": len(unread),
                "facts": fact_list,
                "combined": combined_state(),
                "overview": None,
                "levels": None,
            }
            if not project.confirmed:
                return payload
            data = project.data
            payload["data"]["overview"], payload["data"]["levels"] = facts(data)
            plan = saved["plan"]
            payload["needs"] = needs.data_needs(
                payload["data"]["overview"], plan["measures"] if plan else [], saved["own_fee"], saved["tariff"]["fee"])
            payload["insights"] = insights.build(data, project.tariff)
            after = None
            if plan:
                tariff = project.tariff
                measures = [
                    {**m, "result": None if m["type"] == "advice" else analysis.evaluate(data, tariff, [m])}
                    for m in plan["measures"]
                ]
                chosen = [m for m in countable(plan["measures"]) if m["id"] in saved["selected"]]
                combined = analysis.evaluate(data, tariff, chosen)
                after = combined["months"] if chosen else None
                payload["plan"] = {
                    **NO_REPORT,
                    **plan,
                    "measures": measures,
                    "selected": saved["selected"],
                    "combined": combined,
                }
                payload["local_grid"] = localgrid.picture(data, plan["measures"], saved["selected"])
            payload["subscription"] = insights.subscription(payload["data"]["overview"]["months"], project.used_facts(), after)
            return payload

    # Plain `def` handlers run in a worker thread, so slow work does not block the server.
    @app.get("/api/state")
    def get_state():
        return clean(state())

    @app.post("/api/files")
    async def upload(request: Request, filename: str):
        too_large = "The file is larger than 200 MB."
        if int(request.headers.get("content-length") or 0) > importer.MAX_BYTES:
            raise HTTPException(413, too_large)
        content = bytearray()
        async for chunk in request.stream():
            content += chunk
            if len(content) > importer.MAX_BYTES:
                raise HTTPException(413, too_large)
        await run_in_threadpool(project.add, bytes(content), filename)
        return clean(await run_in_threadpool(state))

    @app.post("/api/files/sample")
    def sample():
        project.load_sample()
        return clean(state())

    @app.post("/api/files/sandbox")
    def sandbox():
        project.load_sandbox()
        return clean(state())

    @app.delete("/api/files/{number}")
    def remove(number: int):
        project.remove(number)
        return clean(state())

    @app.post("/api/files/{number}/mapping")
    def mapping(number: int, body: MappingBody):
        project.correct(number, {key: getattr(body, key) for key in body.model_fields_set})
        return clean(state())

    @app.post("/api/files/{number}/interpret")
    def ask_claude(number: int):
        project.file(number)
        data = project.parsed[number].data
        if data is None:
            raise ValueError("The file has no readings")
        version = project.version
        try:
            suggestion = claude.suggest(data)
        except interpret.ClaudeUnavailable as error:
            raise HTTPException(503, f"Claude could not be used ({error}). Choose the column and unit yourself.")
        with project.lock:
            if project.version == version:
                project.file(number)["suggestion"] = suggestion
                project.save()
        return clean(state())

    @app.post("/api/documents/read")
    def read_documents(body: ConsentBody):
        """Send the unread documents to the model. Only ever on the user's explicit request."""
        need_data()
        if not body.consent:
            raise ValueError("The documents are only sent when you say so.")
        with project.lock:
            version, materials = project.version, project.unread()
        readings: dict = {}
        problem = None
        for batch in documents.batches(materials):
            try:
                readings.update(documents.read(model, {n: materials[n] for n in batch}))
            except ai.AIUnavailable as error:
                problem = str(error)
                break
        if problem and not readings:
            raise HTTPException(503, f"The AI could not read the documents ({problem}). Try again.")
        with project.lock:
            if project.version == version and readings:
                project.set_readings(readings)
                project.state["problems"] = [f"Not all documents were read ({problem}). Try again."] if problem else []
                project.save()
        return clean(state())

    @app.post("/api/facts")
    def use_fact(body: FactBody):
        project.use_fact(body.id, body.use)
        return clean(state())

    @app.post("/api/data/confirm")
    def confirm(body: ConfirmBody):
        project.confirm(body.location)
        return clean(state())

    @app.post("/api/data/unconfirm")
    def unconfirm():
        need_data()
        project.unconfirm()
        return clean(state())

    @app.delete("/api/data")
    def reset():
        project.reset()
        return clean(state())

    @app.post("/api/tariff")
    def set_tariff(body: TariffBody):
        tariff = analysis.Tariff(body.fee, body.basis, body.window)
        with project.lock:
            if project.confirmed:
                analysis.overview(project.data, tariff)  # reject a setting that leaves no hours
            project.set_tariff(tariff, body.own)
        return clean(state())

    @app.post("/api/questions")
    def questions():
        data = need_confirmed()
        version = project.version
        _, summary, observations, found = material(data)
        try:
            interview = {**ai.ask_questions(model, summary, observations, found), "ai": True, "note": None}
        except ai.AIUnavailable as error:
            interview = {**ai.standard_questions(), "ai": False,
                         "note": f"The AI is not available ({error}). These are standard questions."}
        for number, question in enumerate(interview["questions"], 1):
            question["id"] = f"q{number}"
        with project.lock:
            if project.version == version:
                project.state.update(interview=interview, answers={}, feedback=[], plan=None, selected=[])
                project.save()
        return clean(state())

    @app.post("/api/plan")
    def make_plan(body: PlanBody):
        data = need_confirmed()
        version = project.version
        interview = project.state["interview"]
        if not interview:
            raise ValueError("Create the questions first")
        answers = {k: v.strip()[:2000] for k, v in body.answers.items() if v.strip()}
        asked = [(q["question"], answers[q["id"]]) for q in interview["questions"] if q["id"] in answers]
        feedback = project.state["feedback"] + ([body.feedback.strip()] if body.feedback.strip() else [])
        overview, summary, observations, found = material(data)
        with project.lock:
            project.state["answers"] = answers  # kept even if the model fails
            project.save()
        previous = project.state["plan"]
        outcomes = [] if not previous else [
            outcome(m, analysis.evaluate(data, project.tariff, [m])) for m in previous["measures"] if m["type"] != "advice"
        ]
        tariff = project.tariff

        def choose(measures: list[dict]) -> tuple[list[str], dict]:
            ids = analysis.best_combination(data, tariff, countable(measures))
            return ids, analysis.evaluate(data, tariff, [m for m in measures if m["id"] in ids])

        try:
            plan = agents.run(
                model, summary=summary, observations=observations, facts=found, answers=asked, feedback=feedback[-5:],
                machines=[m["name"] for m in overview["machines"]], peak_kw=overview["peak_kw"], outcomes=outcomes,
                price=lambda m: analysis.evaluate(data, tariff, [m]), choose=choose,
            )
            plan.update(ai=True, note=None)
        except ai.AIUnavailable as error:
            if project.state["plan"] and project.state["plan"]["ai"]:
                raise HTTPException(503, f"The AI could not be reached ({error}). The previous proposal is kept.")
            plan = {"summary": "", "measures": [], "open_questions": [], **NO_REPORT, "ai": False,
                    "note": f"The AI could not be reached ({error}). Only what can be calculated straight from the data is shown."}
        spoken = [answer for _, answer in asked] + feedback[-5:]
        every = {
            **{o["id"]: {"text": o["text"], "from": o.get("from", "Your meter data")} for o in observations},
            **{f["id"]: {"text": f["statement"], "from": f["file"]} for f in found},
            **{f"A{i}": {"text": text, "from": "Your answer"} for i, text in enumerate(spoken, 1)},
        }
        # what each measure and conclusion rests on, kept as it was when the report was made
        cited = [*plan["measures"], *(f for found_ in plan["findings"].values() for f in found_)]
        plan["sources"] = {key: every[key] for item in cited for key in item["evidence"] if key in every}
        with project.lock:
            if project.version == version:
                project.state.update(plan=plan, feedback=feedback, selected=choose(plan["measures"])[0])
                project.save()
        return clean(state())

    @app.post("/api/answers")
    def keep_answers(body: AnswersBody):
        """Save what has been typed, before the user leaves the questions to add files. No AI call."""
        need_data()
        with project.lock:
            known = {q["id"] for q in (project.state["interview"] or {}).get("questions", [])}
            project.state["answers"] = {k: v.strip()[:2000] for k, v in body.answers.items() if k in known and v.strip()}
            project.save()
        return clean(state())

    @app.post("/api/measures/power")
    def measure_power(body: PowerBody):
        """The user fills in the missing power; the program calculates. No AI call."""
        data = need_confirmed()
        with project.lock:
            plan = project.state["plan"]
            measure = next((m for m in plan["measures"] if m["id"] == body.id), None) if plan else None
            if measure is None:
                raise ValueError("That action no longer exists")
            previous = measure.get("said")
            said = ai.add_power(measure, body.kw, float(analysis.hourly(data)[data.total_column].max()))
            # kept with the user's other remarks, so that the next proposal knows it too
            project.state["feedback"] = [f for f in project.state["feedback"] if f != previous] + [said]
            plan["sources"][f"K{measure['id']}"] = {"text": said, "from": "Your answer"}
            project.state["selected"] = analysis.best_combination(data, project.tariff, countable(plan["measures"]))
            project.save()
        return clean(state())

    @app.post("/api/select")
    def select(body: SelectBody):
        need_confirmed()
        with project.lock:
            if not project.state["plan"]:
                raise ValueError("There is no proposal yet")
            known = {m["id"] for m in project.state["plan"]["measures"] if not m.get("rejected")}
            project.state["selected"] = [i for i in body.selected if i in known]
            project.save()
        return clean(state())

    # before the static files, which catch the rest
    app.include_router(market_api.router(project, model, today))

    if (config.FRONTEND / "index.html").exists():
        app.mount("/", StaticFiles(directory=config.FRONTEND, html=True), name="web")
    else:
        @app.get("/")
        def not_built():
            return JSONResponse({"detail": "The web app is not built. Run 'npm run build' in the frontend folder."})

    return app
