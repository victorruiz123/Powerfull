"""The agent team and the figures behind the report."""
import pytest

from energy import agents, analysis, config, insights
from energy.project import Project

from conftest import answered, gemini, make_csv, measure
from test_api import QUESTIONS, client, ready

REJECTABLE = {"summary": "S", "open_questions": [], "measures": [
    measure(title="Flytta ugnen", evidence=["D1"]), measure(title="Flytta ugnen till natten", move_from=22, move_to=6, evidence=["D1"]),
]}


def reviews(*items):
    return answered({"reviews": [dict(zip(("measure", "verdict", "reason", "evidence"), item)) for item in items]})


def test_an_amount_nobody_calculated_is_left_out():
    allowed = [200.0, 48768.0, 89.0]
    text = "The peak is 200 kW. You save SEK 75,000 per year. The saving is about SEK 48,800. Start at 06:00."
    assert agents.grounded(text, allowed) == "The peak is 200 kW. The saving is about SEK 48,800. Start at 06:00."
    assert agents.grounded("That gives a 30% lower fee.", allowed) == ""
    # a limit the agent suggests is not a claim about money
    assert agents.grounded("Limit the chargers to 30 kW.", allowed, agents._MONEY) == "Limit the chargers to 30 kW."


@pytest.mark.parametrize("invented", [
    "You save SEK 90,000 a year.", "You save 90,000 kr a year.", "You save about 90 thousand SEK.", "You save SEK 90k.",
    "The saving is 70 percent.", "It is worth SEK 1.2 million.", "You save 90 tkr.", "The peak falls by 1,250 kW.",
])
def test_an_invented_figure_is_caught_however_it_is_written(invented):
    assert agents.grounded(invented, [48_768.0, 200.0, 89.0]) == ""


@pytest.mark.parametrize("calculated", [
    "You save SEK 48,800 a year.", "You save about SEK 49 thousand.", "You save 48 800 kr.", "The peak is 1,250 kW.",
    "The fee is SEK 89 per kW.", "The fee is 89,0 kr per kW.",
])
def test_a_calculated_figure_survives_however_it_is_written(calculated):
    assert agents.grounded(calculated, [48_768.0, 1_250.0, 89.0]) == calculated


def test_a_safety_stop_needs_a_requirement_to_point_at():
    measures = [{"id": "m1", "evidence": []}, {"id": "m2", "evidence": []}]
    agents.review(measures, [
        {"measure": "m1", "verdict": "stop", "reason": "Bryter mot kravet.", "evidence": ["F1.1"]},
        {"measure": "m2", "verdict": "stop", "reason": "Verkar dumt.", "evidence": ["D1"]},
        {"measure": "m9", "verdict": "stop", "reason": "Finns inte.", "evidence": ["F1.1"]},
    ], binding={"F1.1"}, allowed=[])
    assert measures[0]["rejected"] and measures[0]["evidence"] == ["F1.1"]
    assert not measures[1]["rejected"] and measures[1]["review"]["verdict"] == "check"


def test_every_measure_gets_a_place_in_the_action_plan():
    measures = [
        {"id": "m1", "type": "shift", "effort": "low"}, {"id": "m2", "type": "shift", "effort": "medium"},
        {"id": "m3", "type": "advice", "effort": "low", "planned": None}, {"id": "m4", "type": "shift", "rejected": True},
    ]
    # advice the program cannot calculate (m3) is never "do now", whatever the editor says
    out = agents.actions(measures, {"now": ["m3", "m2", "m2", "m4", "m7"], "plan": [], "investigate": []})
    assert out == {"now": ["m2", "m1"], "plan": [], "investigate": ["m3"]}


def test_the_report_is_put_together_from_the_agents(tmp_path):
    finding = {"title": "Ugnen skapar toppen", "text": "Toppen är 200 kW. Den kostar 999 000 kr.", "evidence": ["D1", "X"]}
    unsupported = {"title": "Utan stöd", "text": "Bara en tanke.", "evidence": []}
    model, seen = gemini(answered(QUESTIONS), answered(REJECTABLE), agents={
        "peaks": answered({"findings": [finding, unsupported], "open_questions": ["Vad mer startar kl. 07?"]}),
        "operation": (429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}}),
        "safety": reviews(("m1", "check", "Prova en dag först.", []), ("m2", "stop", "Ni sa nej till nattarbete.", ["A1"])),
        "editor": answered({"summary": "Flytta ugnen först.", "now": ["m1"], "plan": ["m2"], "investigate": [],
                            "followup": ["Läs av månadstoppen."]}),
    })
    app = client(tmp_path, model)
    ready(app)
    app.post("/api/questions", json={})
    plan = app.post("/api/plan", json={"answers": {"q1": "Ingen får arbeta på natten."}}).json()["plan"]

    assert plan["ai"] and plan["summary"] == "Flytta ugnen först." and plan["followup"] == ["Läs av månadstoppen."]
    assert plan["findings"]["peaks"] == [{"title": "Ugnen skapar toppen", "text": "Toppen är 200 kW.", "evidence": ["D1"]}]
    assert "D1" in plan["sources"] and "Vad mer startar kl. 07?" in plan["open_questions"]
    # the stopped measure is shown, but never counted or placed in the action plan
    first, second = plan["measures"]
    assert not first["rejected"] and first["review"]["reason"] == "Prova en dag först."
    assert second["rejected"] and second["result"] is not None
    assert plan["selected"] == ["m1"] and plan["actions"] == {"now": ["m1"], "plan": [], "investigate": []}
    assert app.post("/api/select", json={"selected": ["m1", "m2"]}).json()["plan"]["selected"] == ["m1"]

    status = {a["id"]: a for a in plan["agents"]}
    assert not status["operation"]["ok"] and "free quota" in status["operation"]["note"]
    assert all(status[key]["ok"] for key in ("peaks", "contract", "measures", "safety", "editor"))
    assert sorted(s["agent"] for s in seen if s["agent"]) == ["contract", "editor", "operation", "peaks", "safety"]
    reviewer = next(s for s in seen if s["agent"] == "safety")["body"]["input"]
    assert "ACTIONS" in reviewer and "Ingen får arbeta på natten." in reviewer
    editor = next(s for s in seen if s["agent"] == "editor")["body"]["input"]
    assert "RESULTS" in editor and "taken out by the safety review" in editor


def test_the_figures_behind_the_report(tmp_path):
    app = client(tmp_path)
    state = ready(app)
    found = state["insights"]
    assert found["billed_mean_kw"] == 200 and found["drivers"] == [{"name": "Ugn", "kw": 100.0}] and found["unmetered_kw"] == 100
    assert found["ramp"]["to_hour"] == 7 and found["ramp"]["kw"] == 100 and found["ramp"]["starts"][0]["name"] == "Ugn"
    assert found["night"]["kw"] == 50 and found["night"]["meters"] == []  # the oven is off at night
    assert found["heatmap"][0][7] == 200 and found["heatmap"][5][7] == 50
    ten = next(s for s in found["shaving"] if s["cut_pct"] == 10)
    assert ten["kw"] == pytest.approx(20) and ten["kwh"] == pytest.approx(40)  # two hours a day, 20 kW over
    statements = insights.observations(found, 5)
    assert statements[0]["id"] == "D5" and "Ugn 100 kW" in statements[0]["text"]
    assert state["subscription"] is None  # nothing says what the ceiling is


def test_the_ceiling_in_the_contract_is_compared_with_the_peaks():
    months = [{"month": "2025-01", "peak_kw": 700.0}, {"month": "2025-02", "peak_kw": 600.0}]
    facts = [{"subscribed_kw": 640.0, "from_bill": True, "file": "faktura.pdf", "quote": "q"},
             {"overrun_fee": 150.0, "from_bill": True, "file": "faktura.pdf", "quote": "q"}]
    after = [{"month": "2025-01", "after_peak_kw": 630.0}, {"month": "2025-02", "after_peak_kw": 560.0}]
    found = insights.subscription(months, facts, after)
    assert (found["months_over"], found["months_over_after"], found["max_over_kw"]) == (1, 0, 60)
    assert found["annual_sek"] == pytest.approx(60 * 150 / 2 * 12) and found["annual_after_sek"] == 0
    assert insights.subscription(months, [facts[1]]) is None
    assert insights.subscription(months, [{**facts[0], "from_bill": False}]) is None  # only the company's own bill
    text = insights.subscription_observation(found, 9)["text"]
    assert "640 kW" in text and "1 of 2" in text


def test_only_what_is_above_the_kept_load_is_moved(tmp_path):
    app = client(tmp_path)
    ready(app)
    project = Project(tmp_path / "current")
    base = {"type": "shift", "column": "Ugn (kW)", "kw": None, "days": "weekdays", "block": [7, 9], "move": [18, 22]}
    all_of_it = analysis.evaluate(project.data, project.tariff, [base])
    part = analysis.evaluate(project.data, project.tariff, [{**base, "keep_kw": 60}])
    assert all_of_it["avg_peak_cut_kw"] == pytest.approx(100) and part["avg_peak_cut_kw"] == pytest.approx(40)
    assert part["kwh_moved_per_year"] == pytest.approx(all_of_it["kwh_moved_per_year"] * 0.4)


def test_missing_the_worst_day_costs_the_whole_months_saving(tmp_path):
    app = client(tmp_path)
    ready(app)
    project = Project(tmp_path / "current")
    shift = {"type": "shift", "column": "Ugn (kW)", "kw": None, "days": "weekdays", "block": [7, 9], "move": [18, 22]}
    highest_hour = analysis.evaluate(project.data, project.tariff, [shift])
    assert highest_hour["annual_saving_sek"] > 0 and highest_hour["annual_saving_missed_sek"] == 0
    three_days = analysis.evaluate(project.data, analysis.Tariff(97, "top3", "all"), [shift])
    assert three_days["annual_saving_missed_sek"] == pytest.approx(three_days["annual_saving_sek"] * 2 / 3)


def test_the_sandbox_company_loads_and_is_replaced_by_real_files(tmp_path):
    if not config.SANDBOX_COMPANY.is_dir():
        pytest.skip("run scripts/make_sandbox_company.py first")
    app = client(tmp_path)
    data = app.post("/api/files/sandbox", json={}).json()["data"]
    assert data["source"] == "sandbox" and data["combined"]["ready"] and data["combined"]["files"] == 8
    kinds = sorted(f["kind"] for f in data["files"])
    assert kinds.count("measurement") == 8 and kinds.count("document") == 4
    assert data["unread"] == 4  # nothing is sent anywhere until the user asks
    state = app.post("/api/data/confirm", json={"location": "se"}).json()
    assert 600 < state["data"]["overview"]["peak_kw"] < 750 and len(state["insights"]["drivers"]) == 7
    assert state["insights"]["night"]["meters"][0]["name"] == "Ventilation"
    replaced = app.post("/api/files", params={"filename": "egen.csv"}, content=make_csv(),
                        headers={"Content-Type": "application/octet-stream"}).json()
    assert replaced["data"]["source"] == "upload" and len(replaced["data"]["files"]) == 1


def test_the_sandbox_documents_give_facts_the_program_can_check(tmp_path):
    from energy import documents, intake

    if not config.SANDBOX_COMPANY.is_dir():
        pytest.skip("run scripts/make_sandbox_company.py first")
    invoice = config.SANDBOX_COMPANY / "Grid_invoice_November_2026.pdf"
    parsed = intake.parse(invoice.name, invoice.read_bytes())
    assert parsed.kind == "document"

    def checked(**fields) -> dict:
        return documents.check_fact({"category": "tariff", "statement": "s", **fields}, parsed)

    assert checked(quote="Power fee: SEK 89 per kW and month.", fee_sek_per_kw_month=89)["verified"]
    ceiling = checked(quote="Subscribed power: 640 kW", subscribed_kw=640, kw=640)
    assert ceiling["verified"] and ceiling["subscribed_kw"] == 640 and ceiling["kw"] is None
    over = checked(quote="If the subscribed power is exceeded, SEK 150 per excess kW is charged that month.",
                   overrun_fee_sek_per_kw=150, fee_sek_per_kw_month=150)
    assert over["verified"] and over["overrun_fee"] == 150 and over["fee"] is None
    assert not checked(quote="Power fee: SEK 89 per kW and month.", subscribed_kw=89)["verified"]
