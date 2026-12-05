"""Claude's column suggestion, with the real Anthropic SDK against a fake server."""
import json

import anthropic
import httpx2
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from energy import ai, importer, interpret
from energy.api import create_app
from energy.project import Project

INDEX = pd.date_range("2025-03-01", periods=240, freq="h")
FILE = ("Tid;Anläggnings-ID;Mätare 1;Mätare 2;Temperatur\n" + "\n".join(
    f"{t:%Y-%m-%d %H:%M};735999111222;{10 + t.hour};{40 + t.hour};{t.hour}" for t in INDEX)).encode()


def claude(reply: dict, status: int = 200, stop: str = "end_turn"):
    seen: list[dict] = []

    def handler(request):
        seen.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "authentication_error", "message": "no"}})
        return httpx2.Response(200, json={
            "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": json.dumps(reply)}], "stop_reason": stop, "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        })

    client = anthropic.Anthropic(api_key="test-key", max_retries=0,
                                 http_client=httpx2.Client(transport=httpx2.MockTransport(handler)))
    return interpret.Claude(client=client), seen


SUGGESTION = {"total_column": "Mätare 2", "unit": "kWh", "label": "start", "explanation": "Störst och jämn."}


def test_only_names_and_examples_are_sent_and_ids_are_hidden():
    model, seen = claude(SUGGESTION)
    result = model.suggest(importer.load(FILE, "f.csv"))
    assert result == SUGGESTION
    body = seen[0]
    assert body["model"] == "claude-opus-5-5" and body["output_config"]["format"]["type"] == "json_schema"
    sent = body["messages"][0]["content"]
    assert "Mätare 2" in sent and "735999111222" not in sent and "(hidden)" in sent
    assert len(sent) < 3000  # never the whole file
    assert "instructions" in body["system"]


def test_a_suggestion_outside_the_file_or_the_rules_is_dropped():
    model, _ = claude({"total_column": "Temperatur", "unit": "liter", "label": "maybe", "explanation": "x"})
    assert model.suggest(importer.load(FILE, "f.csv")) == {
        "total_column": None, "unit": None, "label": None, "explanation": "x"}


@pytest.mark.parametrize("kwargs,reason", [({"status": 401}, "not accepted"), ({"stop": "refusal"}, "not finished")])
def test_failures_are_explained_without_leaking_anything(kwargs, reason):
    model, _ = claude(SUGGESTION, **kwargs)
    with pytest.raises(interpret.ClaudeUnavailable, match=reason) as error:
        model.suggest(importer.load(FILE, "f.csv"))
    assert "test-key" not in str(error.value)


def test_without_a_sign_in_nothing_is_sent(monkeypatch):
    assert not interpret.Claude().enabled
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert interpret.Claude().enabled


def test_the_suggestion_changes_nothing_until_the_user_accepts_it(tmp_path):
    model, _ = claude(SUGGESTION)
    app = TestClient(create_app(Project(tmp_path / "current"), ai.Gemini(), model))
    app.post("/api/files", params={"filename": "f.csv"}, content=FILE, headers={"Content-Type": "application/octet-stream"})
    state = app.post("/api/files/1/interpret", json={}).json()
    reading = state["data"]["files"][0]["reading"]
    assert state["claude"]["enabled"] and reading["suggestion"] == SUGGESTION
    assert reading["mapping"]["total_column"] is None and not state["data"]["combined"]["ready"]
    state = app.post("/api/files/1/mapping", json={"total_column": "Mätare 2", "unit": "kWh"}).json()
    assert state["data"]["combined"]["ready"] and state["data"]["files"][0]["reading"]["suggestion"] is None
