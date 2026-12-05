"""Asking for what is missing, and calculating once the user fills it in."""
import pytest

from energy import ai, needs

from conftest import answered, gemini, make_csv, measure, own_calls
from test_api import QUESTIONS, client, ready, upload

UNPOWERED = measure(title="Flytta tvätten", equipment="tvätten", measured_column="", kw=0, evidence=["D1"])
TIP = measure(title="Starta i tur och ordning", type="advice", measured_column="", evidence=["D1"])


def overview(machines=(), unmetered=None, months=12):
    return {
        "machines": list(machines), "full_months": months,
        "top_hours": [{"kw": 40.0, "unmetered_kw": unmetered}],
    }


def test_a_missing_power_keeps_what_the_measure_would_do():
    out = ai.check_measures([UNPOWERED, TIP, measure(measured_column="", kw=0, move_from=0, move_to=0, evidence=["D1"])],
                            [], [], 200, known={"D1"})
    waiting, tip, no_hours = out
    assert (waiting["type"], waiting["planned"], waiting["move"], waiting["equipment"]) == ("advice", "shift", [18, 22], "tvätten")
    assert tip["planned"] is None and no_hours["planned"] is None  # a power figure would not help these

    with pytest.raises(ValueError, match="at most your highest peak"):
        ai.add_power(waiting, 500, peak_kw=200)
    with pytest.raises(ValueError):
        ai.add_power(tip, 5, peak_kw=200)
    assert ai.add_power(waiting, 3.5, peak_kw=200) == "tvätten draws 3.5 kW."
    assert (waiting["type"], waiting["kw"], waiting["kw_source"], waiting["not_calculated"]) == ("shift", 3.5, "answer", None)
    assert waiting["evidence"] == ["D1", "Km1"]
    assert (3.5, 3.5) in ai.stated_power([], [waiting["said"]])  # a new proposal knows it too


def test_what_is_asked_for_follows_from_the_material():
    waiting = {"type": "advice", "planned": "shift", "equipment": "tvätten", "title": "Flytta tvätten"}
    found = needs.data_needs(overview(months=3), [waiting], own_fee=False, fee=97.0)
    assert [n["id"] for n in found] == ["machines", "fee", "year"]
    assert "tvätten" in found[0]["text"] and "SEK 97" in found[1]["text"] and "3 full months" in found[2]["text"]

    found = needs.data_needs(overview(["Ugn"], unmetered=30.0), [waiting], own_fee=True, fee=80)
    assert [n["id"] for n in found] == ["power", "unmetered"] and "30 of 40 kW" in found[1]["text"]

    assert needs.data_needs(overview(["Ugn"], unmetered=5.0), [{**waiting, "type": "shift"}], own_fee=True, fee=80) == []


def test_answers_survive_when_more_files_are_added(tmp_path):
    app = client(tmp_path, gemini(answered(QUESTIONS))[0])
    ready(app)
    app.post("/api/questions", json={})
    # typed but not yet used: saved before the user goes to add files
    state = app.post("/api/answers", json={"answers": {"q1": "Ugnen startar.", "q9": "okänd fråga"}}).json()
    assert state["answers"] == {"q1": "Ugnen startar."}

    state = upload(app, b"Ugnen startar klockan sju varje dag.", "anteckning.txt").json()
    assert not state["data"]["confirmed"] and state["plan"] is None
    assert state["answers"] == {"q1": "Ugnen startar."} and state["interview"]["questions"][0]["id"] == "q1"


def test_the_user_fills_in_a_power_and_it_is_calculated(tmp_path):
    plan = {"summary": "S", "measures": [UNPOWERED, TIP], "open_questions": []}
    model, seen = gemini(answered(QUESTIONS), answered(plan), answered(plan))
    app = client(tmp_path, model)
    ready(app, content=make_csv().replace(b"Ugn (kW)", b"Anteckning"))  # only the total is metered
    app.post("/api/questions", json={})
    state = app.post("/api/plan", json={"answers": {}}).json()
    assert state["plan"]["measures"][0]["result"] is None and state["plan"]["selected"] == []
    assert state["needs"][0]["id"] == "machines" and "tvätten" in state["needs"][0]["text"]

    assert app.post("/api/measures/power", json={"id": "m2", "kw": 5}).status_code == 422
    assert app.post("/api/measures/power", json={"id": "m1", "kw": 0}).status_code == 422
    app.post("/api/measures/power", json={"id": "m1", "kw": 40})
    state = app.post("/api/measures/power", json={"id": "m1", "kw": 100}).json()  # corrected
    first = state["plan"]["measures"][0]
    assert first["kw"] == 100 and first["result"]["annual_saving_sek"] > 0 and state["plan"]["selected"] == ["m1"]
    assert state["feedback"] == ["tvätten draws 100 kW."]
    assert state["plan"]["sources"]["Km1"]["text"] == "tvätten draws 100 kW."
    assert len(own_calls(seen)) == 2  # calculating did not ask the model

    app.post("/api/plan", json={"answers": {}})
    assert "tvätten draws 100 kW." in own_calls(seen)[2]["body"]["input"]
