"""Facts from the company's documents: checked against the file before they are used."""
from fastapi.testclient import TestClient

from energy import ai, documents
from energy.api import create_app
from energy.intake import Parsed
from energy.project import Project

from conftest import answered, gemini, make_csv, measure

OCTET = {"Content-Type": "application/octet-stream"}
LIST = "Maskinlista\nMaskin: Härdugn | Effekt (kW): 45\nPlats: Västerås, Sverige\nVentilationen får aldrig stängas av."
BILL = "Elnätsfaktura\nEffektavgift 85,50 kr/kW och månad på månadens högsta timme."


def fact(document, **changes):
    return {
        "document": document, "category": "equipment", "subject": "Härdugn", "statement": "Härdugnen drar 45 kW.",
        "quote": "Maskin: Härdugn | Effekt (kW): 45", "kw": 45, "fee_sek_per_kw_month": 0, "fee_basis": "unknown",
        "fee_window": "unknown", "country": "unknown", **changes,
    }


def about(document, kind="equipment_list", company=True):
    return {"document": document, "type": kind, "about_this_company": company, "summary": "S"}


def text(content) -> Parsed:
    return Parsed("document", text=content)


def test_a_fact_is_verified_only_if_its_quote_and_figures_are_in_the_file():
    check = lambda **changes: documents.check_fact(fact(1, **changes), text(LIST))
    assert check()["verified"]
    assert check(quote="maskin:   härdugn | effekt (kw): 45")["verified"]  # spacing and case do not matter
    assert not check(quote="Härdugnen drar 45 kW")["verified"]  # made up wording
    wrong = check(kw=90)
    assert not wrong["verified"] and "90 kW" in wrong["problem"]
    assert not check(quote="Ventilationen får aldrig stängas av.")["verified"]  # does not state 45 kW
    assert not documents.check_fact(fact(1), Parsed("image", blob=b"x", mime="image/jpeg"))["verified"]


def test_kwh_is_not_read_as_power_and_a_fee_must_be_per_kw():
    energy = documents.check_fact(fact(1, quote="Förbrukning 45 kWh"), text("Förbrukning 45 kWh"))
    assert not energy["verified"]
    price = fact(1, category="tariff", kw=0, quote="Effektavgift 85,50 kr/kW", fee_sek_per_kw_month=85.5, fee_basis="top3")
    checked = documents.check_fact(price, text(BILL))
    assert checked["verified"] and checked["fee"] == 85.5 and checked["basis"] is None  # "three" is not quoted
    per_kwh = fact(1, kw=0, quote="85,50 öre/kWh", fee_sek_per_kw_month=85.5)
    assert not documents.check_fact(per_kwh, text("85,50 öre/kWh"))["verified"]


def test_general_literature_never_becomes_a_fact_about_the_company():
    reply = {"documents": [about(1, "general", True), about(2)], "facts": [fact(1), fact(2), fact(7)]}
    out = documents.interpret(reply, {1: text(LIST), 2: text(LIST)})
    assert not out[1]["about_company"] and out[1]["facts"] == []
    assert len(out[2]["facts"]) == 1 and set(out) == {1, 2}


def test_documents_are_grouped_and_sent_without_their_names():
    many = {n: text("x" * 50_000) for n in range(1, 8)}
    assert [len(batch) for batch in documents.batches(many)] == [3, 3, 1]
    mixed = documents.content({4: text(LIST), 5: Parsed("image", blob=b"abc", mime="image/jpeg")})
    assert [block["type"] for block in mixed] == ["text", "text", "image"] and mixed[2]["data"] == "YWJj"
    assert documents.content({4: text("a")}) == "DOKUMENT 4:\na"


def upload(app, name, content):
    return app.post("/api/files", params={"filename": name}, content=content, headers=OCTET).json()


def test_documents_ground_the_proposal_so_that_nothing_has_to_be_asked(tmp_path):
    reading = {
        "documents": [about(2), about(3, "invoice")],
        "facts": [
            fact(2),
            fact(2, category="site", subject="Plats", statement="Anläggningen ligger i Västerås.", kw=0,
                 quote="Plats: Västerås, Sverige", country="se"),
            fact(2, statement="Kompressorn drar 30 kW.", quote="Kompressor 30 kW", kw=30),  # not in the file
            fact(3, category="tariff", subject="Effektavgift", statement="85,50 kr per kW och månad.", kw=0,
                 quote="Effektavgift 85,50 kr/kW och månad på månadens högsta timme.", fee_sek_per_kw_month=85.5,
                 fee_basis="max"),
        ],
    }
    plan = {"summary": "S", "open_questions": [], "measures": [
        measure(title="Förvärm ugnen", measured_column="", kw=45, evidence=["F2.1"], effort="low"),
        measure(title="Allmänt tips", measured_column="", kw=0, type="advice", evidence=[]),
    ]}
    model, seen = gemini(answered(reading), answered({"intro": "Allt framgår.", "questions": []}), answered(plan))
    app = TestClient(create_app(Project(tmp_path / "current"), model))
    upload(app, "förbrukning.csv", make_csv())
    upload(app, "maskinlista.txt", LIST.encode())
    state = upload(app, "faktura.md", BILL.encode())
    assert state["data"]["unread"] == 2 and not seen  # nothing is sent without being asked for

    assert app.post("/api/documents/read", json={"consent": False}).status_code == 422 and not seen
    state = app.post("/api/documents/read", json={"consent": True}).json()
    sent = seen[0]["body"]["input"]
    assert "DOKUMENT 2" in sent and "maskinlista" not in sent and "Tidpunkt;Total" not in sent
    facts = state["data"]["facts"]
    assert [(f["id"], f["verified"], f["use"]) for f in facts] == [
        ("F2.1", True, True), ("F2.2", True, True), ("F2.3", False, False), ("F3.1", True, True)]
    assert state["data"]["unread"] == 0 and state["data"]["suggested_location"]["value"] == "se"
    # the fee comes from the company's own bill
    assert state["tariff"]["fee"] == 85.5 and state["own_fee"] and state["tariff_source"]["file"] == "faktura.md"
    without = app.post("/api/facts", json={"id": "F3.1", "use": False}).json()
    assert without["tariff"]["fee"] == 97 and not without["own_fee"] and without["tariff_source"] is None
    app.post("/api/facts", json={"id": "F3.1", "use": True})

    state = app.post("/api/data/confirm", json={"location": "se"}).json()
    assert state["assumptions"] == []
    state = app.post("/api/questions", json={}).json()
    assert state["interview"]["questions"] == [] and "F2.1" in seen[1]["body"]["input"] and "F2.3" not in seen[1]["body"]["input"]

    state = app.post("/api/plan", json={"answers": {}}).json()
    measures = state["plan"]["measures"]
    assert [m["title"] for m in measures] == ["Förvärm ugnen"]  # the unsupported tip is gone
    assert measures[0]["kw_source"] == "document" and measures[0]["effort"] == "low"
    assert state["plan"]["sources"]["F2.1"] == {"text": "Härdugnen drar 45 kW.", "from": "maskinlista.txt"}
    assert measures[0]["result"]["annual_saving_sek"] > 0

    # removing the document takes its facts and what rested on them with it
    state = app.request("DELETE", "/api/files/2", json={}).json()
    assert [f["id"] for f in state["data"]["facts"]] == ["F3.1"] and state["plan"] is None


def test_a_failed_reading_leaves_the_documents_unread(tmp_path):
    busy = (429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})
    model, _ = gemini(busy)
    app = TestClient(create_app(Project(tmp_path / "current"), model))
    upload(app, "m.txt", LIST.encode())
    response = app.post("/api/documents/read", json={"consent": True})
    assert response.status_code == 503 and "gratiskvoten" in response.json()["detail"]
    assert app.get("/api/state").json()["data"]["unread"] == 1


def test_without_a_key_nothing_is_read(tmp_path):
    app = TestClient(create_app(Project(tmp_path / "current"), ai.Gemini()))
    upload(app, "m.txt", LIST.encode())
    assert app.post("/api/documents/read", json={"consent": True}).status_code == 503
