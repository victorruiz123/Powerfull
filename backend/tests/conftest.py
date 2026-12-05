"""Shared fixtures. No test reads the .env key or reaches a real API."""
import json

import httpx2
import numpy as np
import pandas as pd
import pytest
from google import genai
from google.genai import types

from energy import ai


@pytest.fixture(autouse=True)
def no_real_credentials(monkeypatch, tmp_path):
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ENERGY_GEMINI_MODEL",
                 "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ENERGY_CLAUDE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    # a Claude sign-in saved on this machine must not be used either
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path / "no-claude-config"))


def make_csv(days: int = 40, minutes: int = 60, peak_kw: float = 200.0, unit: str = "kW") -> bytes:
    """A made-up site: 50 kW base, 100 kW in working hours, plus a 'Ugn' that adds up to the peak at 07-09."""
    index = pd.date_range("2025-01-06", periods=days * 24 * 60 // minutes, freq=f"{minutes}min")
    weekday = index.day_of_week < 5
    working = weekday & (index.hour >= 6) & (index.hour < 16)
    oven = np.where(weekday & (index.hour >= 7) & (index.hour < 9), peak_kw - 100.0, 0.0)
    total = np.where(working, 100.0, 50.0) + oven
    frame = pd.DataFrame({"Tidpunkt": index.strftime("%Y-%m-%d %H:%M"), f"Total ({unit})": total, f"Ugn ({unit})": oven})
    return frame.to_csv(index=False, sep=";", decimal=",").encode("utf-8")


@pytest.fixture
def csv_file() -> bytes:
    return make_csv()


AGENTS = {  # a phrase in each report agent's instructions
    "peaks": "an analyst of power peaks", "contract": "an adviser on grid contracts", "operation": "You are an operations analyst",
    "safety": "You review safety and operations", "editor": "You are the editor",
}


def agent_of(body: dict) -> str | None:
    system = body.get("system_instruction", "")
    return next((key for key, phrase in AGENTS.items() if phrase in system), None)


def gemini(*replies, agents: dict | None = None):
    """The real Google SDK talking to a fake server. Each reply is (status, body).

    The replies are used in order. The report agents that run beside the measures
    engineer are answered by who asks instead: `agents` gives a reply per agent id,
    and the ones left out say nothing.
    """
    queue, seen = list(replies), []

    def handler(request):
        body = json.loads(request.content)
        who = agent_of(body)  # agents call at the same time, so nothing shared is read back
        seen.append({"url": str(request.url), "headers": request.headers, "body": body, "agent": who})
        status, reply = (agents or {}).get(who, answered({})) if who else queue.pop(0)
        return httpx2.Response(status, json=reply)

    client = genai.Client(
        api_key="test-key",
        http_options=types.HttpOptions(
            httpx_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    return ai.Gemini(client=client), seen


def own_calls(seen: list) -> list:
    """The calls that are not one of the report agents: documents, questions and measures, in order."""
    return [call for call in seen if call["agent"] is None]


def answered(data: dict, status: str = "completed"):
    return 200, {
        "id": "v1_test", "status": status, "model": "gemini-3.8-flash",
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(data)}]}],
        "usage": {"total_input_tokens": 10, "total_output_tokens": 5},
    }


def measure(**changes) -> dict:
    return {
        "title": "Flytta ugnen", "why": "Den går vid toppen.", "how": ["Starta tidigare"], "check_first": ["Kvaliteten"],
        "type": "shift", "measured_column": "Ugn (kW)", "kw": 0, "days": "weekdays",
        "block_from": 7, "block_to": 9, "move_from": 18, "move_to": 22, **changes,
    }
