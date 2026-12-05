"""The whole flow through the web API: upload, check, documents, questions, proposal."""
import json

import pytest
from fastapi.testclient import TestClient

from energy import ai
from energy.api import create_app
from energy.project import Project

from conftest import answered, gemini, make_csv, measure, own_calls

OCTET = {"Content-Type": "application/octet-stream"}
QUESTIONS = {"intro": "Toppar kl 7.", "questions": [{"question": "Vad startar kl 7?", "why": "w", "example": "e"}]}
PLAN = {"summary": "Ugnen skapar toppen.", "measures": [measure(), measure(title="Råd", type="advice")], "open_questions": []}


def client(tmp_path, model=None):
    return TestClient(create_app(Project(tmp_path / "current"), model or ai.Gemini()))


def upload(app, content=None, name="vår fil.csv"):
    return app.post("/api/files", params={"filename": name}, content=make_csv() if content is None else content, headers=OCTET)


def confirm(app, location="se"):
    return app.post("/api/data/confirm", json={"location": location})


def ready(app, **kwargs):
    upload(app, **kwargs)
    return confirm(app).json()


def delete(app, path):
    return app.request("DELETE", path, json={}).json()


def test_nothing_is_analysed_before_the_user_confirms(tmp_path):
    app = client(tmp_path)
    data = upload(app).json()["data"]
    assert not data["confirmed"] and data["overview"] is None and data["levels"] is None
    assert data["combined"]["ready"] and data["combined"]["stats"]["max_interval_kw"] == 200
    reading = data["files"][0]["reading"]
    assert reading["mapping"]["total_column"] == "Total (kW)" and reading["preview"][0]["kw"] == 50
    for path, body in (("/api/questions", {}), ("/api/plan", {"answers": {}}), ("/api/select", {"selected": []})):
        response = app.post(path, json=body)
        assert response.status_code == 422 and "approve" in response.json()["detail"]

    assert confirm(app, "mars").status_code == 422
    state = confirm(app).json()
    assert state["data"]["confirmed"] and state["data"]["overview"]["peak_kw"] == 200
    assert app.post("/api/data/unconfirm", json={}).json()["data"]["overview"] is None


def test_a_file_with_open_questions_cannot_be_confirmed(tmp_path):
    app = client(tmp_path)
    data = upload(app, make_csv().replace(b" (kW)", b"")).json()["data"]
    assert not data["combined"]["ready"] and data["combined"]["stats"] is None and "unit" in data["combined"]["questions"][0]
    assert confirm(app).status_code == 422
    data = app.post("/api/files/1/mapping", json={"unit": "kW", "machines": ["Ugn"]}).json()["data"]
    assert data["combined"]["ready"] and data["files"][0]["reading"]["mapping"]["machines"] == ["Ugn"]
    assert confirm(app).json()["data"]["overview"]["peak_kw"] == 200
    # a new total column drops the unit chosen for the old one
    data = app.post("/api/files/1/mapping", json={"total_column": "Ugn"}).json()["data"]
    assert data["files"][0]["reading"]["mapping"]["unit"] is None and not data["confirmed"]
    data = app.post("/api/files/1/mapping", json={"total_column": None, "unit": "kW"}).json()["data"]
    assert data["files"][0]["reading"]["mapping"]["total_column"] == "Total"
    assert app.post("/api/files/9/mapping", json={"unit": "kW"}).status_code == 422


def test_money_is_labelled_as_an_assumption_until_it_is_not(tmp_path):
    app = client(tmp_path)
    upload(app)
    state = confirm(app, "other").json()
    assert "Hypothetical Swedish scenario" in state["assumptions"][0] and "assumption" in state["assumptions"][1]
    assert "SEK 97" in state["assumptions"][1] and "Ellevio" in state["assumptions"][1]
    state = app.post("/api/tariff", json={"fee": 120, "basis": "max", "window": "all"}).json()
    assert "SEK 120" in state["assumptions"][1] and "Ellevio" not in state["assumptions"][1]
    app.post("/api/tariff", json={"fee": 120, "basis": "max", "window": "all", "own": True})
    state = confirm(app, "se").json()
    assert state["assumptions"] == []


def test_full_flow_with_ai(tmp_path):
    model, seen = gemini(answered(QUESTIONS), answered(PLAN))
    app = client(tmp_path, model)
    assert app.get("/api/state").json()["data"] is None

    state = ready(app)
    assert state["data"]["overview"]["peak_kw"] == 200

    state = app.post("/api/questions", json={}).json()
    assert state["interview"]["ai"] and state["interview"]["questions"][0]["id"] == "q1"

    state = app.post("/api/plan", json={"answers": {"q1": "Ugnen startar."}}).json()
    plan = state["plan"]
    assert plan["selected"] == ["m1"] and plan["measures"][1]["result"] is None
    alone = plan["measures"][0]["result"]["annual_saving_sek"]
    assert alone > 0 and plan["combined"]["annual_saving_sek"] == pytest.approx(alone)
    # every measure shows what it rests on, here the oven's own meter
    evidence = plan["measures"][0]["evidence"]
    assert evidence and "The meter Ugn (kW)" in plan["sources"][evidence[0]]["text"]
    assert "Ugnen startar." in own_calls(seen)[1]["body"]["input"] and "OBSERVATIONS" in own_calls(seen)[1]["body"]["input"]
    assert "vår fil" not in seen[0]["body"]["input"]  # the file name is not sent
    assert '"site_location": "Sweden"' in seen[0]["body"]["input"]

    assert app.post("/api/select", json={"selected": []}).json()["plan"]["combined"]["annual_saving_sek"] == 0
    doubled = app.post("/api/tariff", json={"fee": 194, "basis": "max", "window": "all"}).json()
    assert doubled["data"]["overview"]["annual_fee_sek"] == pytest.approx(194 * 200 * 12)

    # everything survives a restart of the server
    again = client(tmp_path).get("/api/state").json()
    assert again["answers"] == {"q1": "Ugnen startar."} and again["plan"]["summary"] == PLAN["summary"]

    cleared = delete(app, "/api/data")
    assert cleared["data"] is None and not list((tmp_path / "current").iterdir())


def test_a_save_from_the_one_file_version_is_checked_again(tmp_path):
    folder = tmp_path / "current"
    folder.mkdir()
    (folder / "upload.csv").write_bytes(make_csv())
    (folder / "project.json").write_text(json.dumps({
        "schema": 2, "source": "upload", "filename": "gammal.csv",
        "tariff": {"fee": 80.0, "basis": "max", "window": "all"},
        "interview": {"questions": []}, "plan": {"summary": "gammalt förslag"},
    }), encoding="utf-8")
    state = client(tmp_path).get("/api/state").json()
    assert [f["name"] for f in state["data"]["files"]] == ["gammal.csv"] and not state["data"]["confirmed"]
    assert state["interview"] is None and state["plan"] is None and state["tariff"]["fee"] == 80
    assert not (folder / "upload.csv").exists()


def test_flow_without_ai_uses_standard_questions_and_data_only(tmp_path):
    app = client(tmp_path)
    ready(app)
    state = app.post("/api/questions", json={}).json()
    assert not state["interview"]["ai"] and "standard questions" in state["interview"]["note"].lower()
    assert len(state["interview"]["questions"]) == 5
    state = app.post("/api/plan", json={"answers": {}}).json()
    assert state["plan"]["measures"] == [] and not state["plan"]["ai"] and state["data"]["levels"]


def test_a_failed_retry_keeps_the_previous_proposal(tmp_path):
    busy = (429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})
    model, seen = gemini(answered(QUESTIONS), answered(PLAN), busy)
    app = client(tmp_path, model)
    ready(app)
    app.post("/api/questions", json={})
    app.post("/api/plan", json={"answers": {}})
    response = app.post("/api/plan", json={"answers": {}, "feedback": "Ugnen kan inte flyttas"})
    assert "calculation of the previous proposal" in own_calls(seen)[2]["body"]["input"] and "lowered the cost" in own_calls(seen)[2]["body"]["input"]
    assert response.status_code == 503 and "is kept" in response.json()["detail"]
    assert app.get("/api/state").json()["plan"]["summary"] == PLAN["summary"]


def test_sample_data(tmp_path):
    app = client(tmp_path)
    state = app.post("/api/files/sample", json={}).json()
    assert state["data"]["source"] == "sample" and state["data"]["location"] == "other" and not state["data"]["confirmed"]
    state = confirm(app, "other").json()
    assert state["data"]["overview"]["peak_kw"] == pytest.approx(543.9)
    assert "Hypothetical Swedish scenario" in state["assumptions"][0]
    # the company's own file replaces the example instead of mixing with it
    state = upload(app).json()
    assert state["data"]["source"] == "upload" and [f["name"] for f in state["data"]["files"]] == ["vår fil.csv"]


def test_a_changed_set_of_files_clears_old_answers(tmp_path):
    app = client(tmp_path)
    ready(app)
    app.post("/api/questions", json={})
    state = upload(app, b"Ugnen startar klockan sju varje dag.", "anteckning.txt").json()
    assert state["interview"] is None and not state["data"]["confirmed"]  # back to the check, to see the new file
    assert state["data"]["combined"]["ready"]
    again = upload(app).json()
    assert len(again["data"]["files"]) == 2 and "already uploaded" in again["problems"][0]
    state = delete(app, "/api/files/1")
    assert [f["name"] for f in state["data"]["files"]] == ["anteckning.txt"]
    assert state["data"]["combined"] is None and not state["data"]["confirmed"]
    assert delete(app, "/api/files/2")["data"] is None


def test_anything_can_be_uploaded_without_breaking_the_rest(tmp_path):
    app = client(tmp_path)
    upload(app)
    state = upload(app, b"\x00\x01\x02skr\x00p", "program.exe").json()
    state = upload(app, b"skr\xc3\xa4p", "trasig.csv").json()
    assert [f["kind"] for f in state["data"]["files"]] == ["measurement", "unreadable", "document"]
    assert state["data"]["combined"]["ready"] and confirm(app).status_code == 200


def test_requests_other_sites_could_make_are_refused(tmp_path):
    app = client(tmp_path)
    assert app.post("/api/files/sample", content="{}", headers={"Content-Type": "text/plain"}).status_code == 415
    assert app.get("/api/state", headers={"Host": "evil.example"}).status_code == 400
    assert app.post("/api/plan", json={"answers": {}}).status_code == 422  # no data yet
    assert app.post("/api/files/1/interpret", json={}).status_code == 422
    assert app.post("/api/documents/read", json={"consent": True}).status_code == 422


def test_a_file_name_cannot_escape_the_project_folder(tmp_path):
    app = client(tmp_path)
    assert upload(app, name="..\\..\\x.csv").status_code == 200
    assert sorted(p.relative_to(tmp_path / "current").as_posix() for p in (tmp_path / "current").rglob("*")) == [
        "files", "files/1.csv", "project.json"]
    assert not (tmp_path / "x.csv").exists()
