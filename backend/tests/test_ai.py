"""The two model calls, with the real Google SDK against a fake server."""
import json

import pytest

from energy import ai

from conftest import answered, gemini, measure

MACHINES = ["Ugn (kW)"]


def test_request_shape_and_parsed_questions():
    model, seen = gemini(answered({"intro": "Hej", "questions": [{"question": "Vad startar kl 7?", "why": "w", "example": "e"}]}))
    result = ai.ask_questions(model, '{"x":1}')
    assert result == {"intro": "Hej", "questions": [{"question": "Vad startar kl 7?", "why": "w", "example": "e"}]}
    body = seen[0]["body"]
    assert seen[0]["url"].endswith("/interactions") and seen[0]["headers"]["x-goog-api-key"] == "test-key"
    assert body["model"] == "gemini-3.8-flash" and body["store"] is False
    assert body["response_format"]["mime_type"] == "application/json" and body["response_format"]["schema"]["properties"]
    assert body["generation_config"]["thinking_level"] == "low"
    assert body["input"] == 'DATA:\n{"x":1}\n\nFACTS:\nNo documents give any facts.'
    assert "instructions" in body["system_instruction"]


@pytest.mark.parametrize(
    "reply,reason",
    [
        ((400, {"error": {"code": 400, "message": "API key not valid.", "status": "INVALID_ARGUMENT"}}), "key was not accepted"),
        ((429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}}), "free quota"),
        (answered({"intro": ""}), "no questions"),
        (answered({}, status="incomplete"), "not finished"),
        ((200, {"id": "v1", "status": "completed", "model": "m",
                "steps": [{"type": "model_output", "content": [{"type": "text", "text": "not json"}]}]}), "could not be read"),
    ],
)
def test_failures_are_explained_without_leaking_anything(reply, reason):
    model, _ = gemini(reply)
    with pytest.raises(ai.AIUnavailable, match=reason) as error:
        ai.ask_questions(model, "{}")
    assert "test-key" not in str(error.value)


def test_without_a_key_nothing_is_sent():
    model = ai.Gemini()
    assert not model.enabled
    with pytest.raises(ai.AIUnavailable, match="key"):
        model.ask_json("s", "c", {})


def test_a_google_key_for_something_else_is_not_used(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "other")
    assert not ai.Gemini().enabled


def test_power_counts_only_if_the_user_stated_it():
    stated = ai.stated_power([("Vad drar mycket?", "Ugnen 80 kW, truckar 20-30 kW, start kl 7")], [])
    assert (80, 80) in stated and (20, 30) in stated and (7, 7) not in stated
    asked = ai.stated_power([("Hur många kW drar ugnen?", "ungefär 80, från kl 7")], [])
    assert (80, 80) in asked and (7, 7) not in asked
    assert ai.stated_power([("Vad gör ni?", "45 anställda och 200 kWh")], []) == []


def test_power_is_read_from_english_answers():
    stated = ai.stated_power([("What uses a lot?", "The furnace 1,200 kW, trucks 20 to 30 kW, 500 kilowatt hours a day")], [])
    assert (1200, 1200) in stated and (20, 30) in stated and (500, 500) not in stated
    asked = ai.stated_power([("How many kW does the oven draw?", "about 80.5, from 7 am until 16")], [])
    assert asked == [(80.5, 80.5)]
    # a question about the power fee does not turn a bare number into a power figure
    assert ai.stated_power([("What do you know about your power fee?", "We have 2 meters")], []) == []


def test_model_measures_are_checked_before_anything_is_calculated():
    raw = [
        measure(),
        measure(measured_column="", kw=80),               # the user said 80 kW
        measure(measured_column="", kw=65),               # invented by the model
        measure(measured_column="Hittepåmaskin", kw=0),   # no such meter
        measure(block_from=9, block_to=9),                # no usable hours
        measure(type="something"),
    ]
    out = ai.check_measures(raw, MACHINES, [(80.0, 80.0)], peak_kw=200)
    assert len(out) == ai.MAX_MEASURES
    assert [(m["type"], m["kw_source"]) for m in out[:2]] == [("shift", "data"), ("shift", "answer")]
    assert [m["type"] for m in out[2:]] == ["advice"] * (ai.MAX_MEASURES - 2)
    assert out[2]["kw"] is None and "kW" in out[2]["not_calculated"]
    assert ai.check_measures("nonsense", MACHINES, [], 200) == []


OBSERVATIONS = [
    {"id": "D1", "text": "Toppen ligger kl 07", "machine": None},
    {"id": "D2", "text": "Ugnen drar 100 kW", "machine": "Ugn (kW)"},
]
FACT = {"id": "F3.1", "category": "equipment", "statement": "Kompressorn drar 45 kW.", "quote": "Effekt (kW): 45", "kw": 45.0}


def test_plan_includes_the_material_answers_and_feedback():
    model, seen = gemini(answered({"summary": "S", "measures": [measure()], "open_questions": ["Q?"]}))
    plan = ai.make_plan(model, "{}", [("Fråga ett", "Svar ett")], ["Ugnen kan inte flyttas"], MACHINES, 200,
                        observations=OBSERVATIONS, facts=[FACT])
    assert plan["summary"] == "S" and plan["measures"][0]["column"] == "Ugn (kW)" and plan["open_questions"] == ["Q?"]
    assert plan["measures"][0]["evidence"] == ["D2"]  # the meter the measure rests on
    sent = seen[0]["body"]["input"]
    assert "A1. Question: Fråga ett\nAnswer: Svar ett" in sent and "A2. Ugnen kan inte flyttas" in sent
    assert "D1: Toppen ligger kl 07" in sent and "F3.1 (equipment): Kompressorn drar 45 kW." in sent
    assert "thinking_level" not in seen[0]["body"]["generation_config"]
    json.dumps(plan)


def test_no_questions_is_a_valid_answer():
    model, _ = gemini(answered({"intro": "Allt framgår.", "questions": []}))
    assert ai.ask_questions(model, "{}")["questions"] == []


def test_a_document_figure_can_be_calculated_and_is_attributed():
    raw = [
        measure(measured_column="", kw=45, evidence=["D1"]),     # in the equipment list
        measure(measured_column="", kw=80, evidence=["A1"]),     # the user said it
        measure(measured_column="", kw=60, evidence=["D1"]),     # nobody said 60 kW
        measure(measured_column="", kw=0, type="advice", evidence=["Z9"]),  # rests on nothing real
        measure(measured_column="", kw=45, evidence=[]),         # the figure itself is the evidence
    ]
    out = ai.check_measures(
        raw, MACHINES, [(80.0, 80.0)], 200, documented=[(45.0, "F3.1")], known={"D1", "A1", "F3.1"},
        answered=[("Hur mycket drar ugnen?", "80 kW")],
    )
    assert [(m["type"], m["kw_source"], m["evidence"]) for m in out] == [
        ("shift", "document", ["D1", "F3.1"]), ("shift", "answer", ["A1"]),
        ("advice", None, ["D1"]), ("shift", "document", ["F3.1"]),
    ]
    assert out[2]["kw"] is None
