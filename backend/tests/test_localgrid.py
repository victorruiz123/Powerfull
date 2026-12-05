"""The local grid: the neighbours, the forecast, the suggested trades and the person's yes or no."""
import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from energy import ai, grid_agent, importer, localgrid
from energy.api import create_app
from energy.project import Project

from conftest import answered, gemini, make_csv, measure

OCTET = {"Content-Type": "application/octet-stream"}
FRIDAY = date(2026, 12, 4)
MONTHS = [{"billed_kw": kw, "partial": partial} for kw, partial in ((640, False), (660, False), (620, False), (90, True))]


def neighbour(key, limit, price, load):
    return localgrid.Neighbour(key, f"Company {key}", "Testing", limit, price, tuple(load))


def day(base, **hours):
    """24 values: `base`, except the hours given as h7=..."""
    return [hours.get(f"h{h}", base) for h in range(24)]


def forecast_of(high):
    return {"typical": list(high), "high": list(high)}


def client(tmp_path, model=None, today=FRIDAY):
    return TestClient(create_app(Project(tmp_path / "current"), model or ai.Gemini(), today=lambda: today))


def ready(app, content=None):
    app.post("/api/files", params={"filename": "data.csv"}, content=content or make_csv(peak_kw=600), headers=OCTET)
    return app.post("/api/data/confirm", json={"location": "se"}).json()


def test_the_neighbours_are_the_companies_on_one_feeder():
    others = localgrid.neighbours()
    assert [n.name for n in others] == ["Northline Foods", "Bergström Cold Storage", "Mälardal Packaging"]
    assert all(len(n.load) == 24 for n in others)
    for n in others:
        for hour in range(24):
            assert not (n.short(hour) and n.spare(hour))  # never both at once
    assert any(n.short(h) for n in others for h in range(24))


def test_the_plan_is_for_the_next_working_day():
    assert localgrid.next_working_day(date(2026, 12, 7)) == date(2026, 12, 8)
    assert localgrid.next_working_day(FRIDAY) == localgrid.next_working_day(date(2026, 12, 5)) == date(2026, 12, 7)


def test_the_forecast_comes_from_recent_working_days():
    data = importer.load(make_csv(days=40, peak_kw=600), "data.csv")
    out = localgrid.forecast(data)
    assert out["typical"][7] == out["high"][7] == 600 and out["typical"][12] == 100 and out["typical"][2] == 50
    assert out["days"] == 20  # the working days within the last four weeks
    with pytest.raises(ValueError, match="working days"):
        localgrid.forecast(importer.load(make_csv(days=4), "data.csv", min_days=0))


def test_the_assumed_limit_is_a_tenth_below_a_usual_monthly_peak():
    assert localgrid.default_limit(MONTHS) == 580  # the part month is not counted
    assert localgrid.default_limit([{"billed_kw": 52, "partial": True}]) == 45
    assert localgrid.default_limit([{"billed_kw": 4, "partial": False}]) == 4


def test_buy_what_you_may_go_above_the_limit_from_the_cheapest_first():
    others = (neighbour("A", 100, 1.0, day(40)), neighbour("B", 100, 0.5, day(100, h7=70)))
    found = localgrid.suggestions(forecast_of(day(400, h7=580)), 500, others)
    buys = [t for t in found if t["kind"] == "buy"]
    # 80 kW short: B is cheaper but has 30, the rest comes from A, which has 60
    assert [(t["company_id"], t["kw"], t["from"], t["to"], t["sek"]) for t in buys] == [("A", 50, 7, 8, 50), ("B", 30, 7, 8, 15)]
    assert all(t["your_high_kw"] == 580 for t in buys)


def test_sell_only_what_a_neighbour_lacks_and_you_will_not_use():
    others = (neighbour("A", 100, 1.0, day(80, h3=130, h4=128, h9=400)),)
    found = localgrid.suggestions(forecast_of(day(200, h9=490)), 500, others)
    # hours 3 and 4 become one trade at what holds all through; at 9 only 10 kW is left of your own room
    assert [(t["kind"], t["kw"], t["from"], t["to"], t["sek"]) for t in found] == [("sell", 28, 3, 5, 56), ("sell", 10, 9, 10, 10)]
    assert found[0]["their_kw"] == 30


def test_small_amounts_and_quiet_days_give_no_trades():
    others = (neighbour("A", 100, 1.0, day(80, h3=103, h5=107)),)
    assert localgrid.suggestions(forecast_of(day(498)), 500, others) == []  # 3 kW, and 7 kW for one hour


def test_only_the_largest_trades_are_listed():
    hours = {f"h{h}": 100 + 10 * h for h in range(2, 24, 2)}  # eleven separate shortages, each larger than the last
    found = localgrid.suggestions(forecast_of(day(200)), 500, (neighbour("A", 100, 1.0, day(80, **hours)),))
    assert [t["from"] for t in found] == [12, 14, 16, 18, 20, 22]  # the six largest, in time order


def test_the_report_is_told_what_its_actions_mean_for_the_grid():
    data = importer.load(make_csv(days=40, peak_kw=600), "data.csv")
    oven = {"id": "m1", "type": "shift", "column": "Ugn (kW)", "kw": None, "days": "weekdays", "block": [7, 9], "move": [18, 22]}
    picture = localgrid.picture(data, [oven], ["m1"])
    hour = picture["busiest_hour"]
    assert hour in (7, 8) and picture["relief"]["m1"] == picture["relief_chosen"] == 500
    assert picture["after"][hour] == 100 and picture["after"][19] == 50 + 250
    assert localgrid.picture(data, [oven], [])["after"] is None
    assert "local grid" in localgrid.observation(data, 9)["text"].lower() and localgrid.observation(data, 9)["id"] == "D9"


def test_nothing_is_traded_before_the_data_is_approved(tmp_path):
    app = client(tmp_path)
    assert app.get("/api/market").json() == {"ready": False, "reason": None, "has_data": False}
    app.post("/api/files", params={"filename": "data.csv"}, content=make_csv(), headers=OCTET)
    assert app.get("/api/market").json()["has_data"] is True
    assert app.post("/api/market/decide", json={"id": "x", "decision": "accepted"}).status_code == 422


def test_a_person_accepts_or_declines_each_trade(tmp_path):
    app = client(tmp_path)
    ready(app)
    view = app.get("/api/market").json()
    assert view["ready"] and view["date"] == "2026-12-07" and not view["is_tomorrow"]
    assert view["limit"] == {"kw": 540, "assumed_kw": 540, "own": False} and view["agent"] == "off"
    trades = view["suggestions"]
    assert {t["kind"] for t in trades} == {"buy", "sell"} and all(t["by"] == "program" and t["decision"] is None for t in trades)
    first = trades[0]["id"]

    view = app.post("/api/market/decide", json={"id": first, "decision": "accepted"}).json()
    assert view["suggestions"][0]["decision"] == "accepted"
    assert client(tmp_path).get("/api/market").json()["suggestions"][0]["decision"] == "accepted"  # kept on restart
    view = app.post("/api/market/decide", json={"id": first, "decision": None}).json()
    assert view["suggestions"][0]["decision"] is None
    assert app.post("/api/market/decide", json={"id": "buy-C009-1-2", "decision": "accepted"}).status_code == 409

    # another limit gives other trades, so old answers are not carried over
    app.post("/api/market/decide", json={"id": first, "decision": "declined"})
    view = app.post("/api/market/limit", json={"kw": 700}).json()
    assert view["limit"]["kw"] == 700 and view["limit"]["own"] and {t["kind"] for t in view["suggestions"]} == {"sell"}
    assert all(t["decision"] is None for t in view["suggestions"])
    assert app.post("/api/market/limit", json={"kw": None}).json()["limit"]["kw"] == 540


def test_too_little_data_is_said_plainly(tmp_path, monkeypatch):
    app = client(tmp_path)
    ready(app)
    monkeypatch.setattr(localgrid, "MIN_DAYS", 50)
    view = app.get("/api/market").json()
    assert view["ready"] is False and view["has_data"] and "working days" in view["reason"]
    assert app.get("/api/state").status_code == 200  # the rest of the app is unaffected


def reviewed(view, reason, recommend=True):
    return answered({"trades": [{"id": t["id"], "recommend": recommend, "reason": reason} for t in view["suggestions"]]})


def test_the_agent_explains_the_trades_and_invented_figures_are_removed(tmp_path):
    ready(client(tmp_path))
    plain = client(tmp_path).get("/api/market").json()
    model, seen = gemini(reviewed(plain, "Because you need the room. You will save 98765 kW.", recommend=False))
    app = client(tmp_path, model)
    # the AI has not been used on this company yet, so nothing is sent until the person asks
    assert app.get("/api/market").json()["agent"] == "ask" and not seen

    view = app.post("/api/market/agent", json={}).json()
    assert view["agent"] == "ai" and view["note"] is None
    assert all(t["by"] == "ai" and t["reason"] == "Because you need the room." and not t["recommend"] for t in view["suggestions"])
    sent = seen[0]["body"]
    assert sent["system_instruction"] == grid_agent.SYSTEM and "Northline Foods" in json.dumps(sent, ensure_ascii=False)
    assert "data.csv" not in sent["input"]
    app.post("/api/market/agent", json={})
    assert len(seen) == 1  # asked once for the same trades


def test_without_the_ai_the_trades_still_stand(tmp_path):
    ready(client(tmp_path))
    plain = client(tmp_path).get("/api/market").json()
    model, _ = gemini((500, {"error": {"message": "down"}}), reviewed(plain, "Because the room would stand unused."))
    app = client(tmp_path, model)
    view = app.post("/api/market/agent", json={}).json()
    assert view["agent"] == "off" and "could not be reached" in view["note"]
    assert view["suggestions"] and all(t["by"] == "program" for t in view["suggestions"])
    view = app.post("/api/market/agent", json={}).json()  # trying again works
    assert view["agent"] == "ai" and view["note"] is None


def test_the_agent_carries_on_by_itself_after_an_ai_report(tmp_path):
    model, _ = gemini(answered({"intro": "", "questions": []}))
    app = client(tmp_path, model)
    ready(app)
    app.post("/api/questions", json={})
    assert app.get("/api/market").json()["agent"] == "pending"


def test_the_report_knows_the_local_grid(tmp_path):
    plan = {"summary": "", "open_questions": [], "measures": [measure(evidence=["D1"])]}
    model, seen = gemini(answered({"intro": "", "questions": []}), answered(plan))
    app = client(tmp_path, model)
    assert ready(app)["local_grid"] is None  # not before there is a report
    app.post("/api/questions", json={})
    state = app.post("/api/plan", json={"answers": {}}).json()
    grid = state["local_grid"]
    assert grid["companies"][0] == "Northline Foods" and len(grid["you"]) == 24
    assert grid["relief"]["m1"] > 0 and grid["relief_chosen"] > 0
    # the agents are told when the grid is busy, so that what they propose can help it
    assert "local grid" in seen[1]["body"]["input"].lower()
