# Architecture

A local application: Python backend, React frontend, files on disk. No database server, no cloud services except optional API calls.

```
public sources ──> cli setup ──> data/raw ──> ingest ──> data/processed (Parquet, SQLite)
                                                              │
            data/tariffs (JSON)  data/knowledge (JSON)        │
                         └──────────────┬─────────────────────┘
                                        v
                 analytics ── tariffs ── optimize ── findings        deterministic
                                        │
                                  service.EnergyService   <── data/customers (answers, decisions)
                                   │                 │
                        agent (21 tools)        api (FastAPI) ──> frontend (React)
                          │        │                 ^
                     Gemini or Claude API  offline rules ──────┘
```

## Modules (`backend/energy/`)

| Module | Job |
|---|---|
| `sources/` | Download prices (Rebase), exchange rate, weather; cache responses |
| `ingest/industrial.py` | Frozen-reading removal, meter scaling, meter hierarchy, quality report |
| `facility.py` | One facility: grid series, non-overlapping loads, categories |
| `analytics/` | Consumption, peaks, contributors, baseload, anomalies |
| `tariffs/engine.py` | Bill from a 15-minute profile; season-based yearly indication |
| `optimize/` | Scenarios, heat pump controller, perfect-foresight bound (linear programme), solar |
| `knowledge/` | Audit database (SQLite) and guidance passages (SQLite full-text search) |
| `findings.py` | Turns detections into recommendations with evidence, ranges, questions |
| `profile.py` | Questions only the customer can answer; decisions |
| `service.py` | The one entry point used by both the API and the agent |
| `agent/` | Tool schemas and execution, Gemini and Claude loops (shared instructions and history), offline fallback, figure check |
| `api/main.py` | HTTP endpoints; serves the built frontend |

## Rules the design enforces

- **The grid meter is the authoritative total.** Loads are leaf meters plus per-board remainders.
- **One calculation path.** UI and agent call the same service, so they cannot disagree.
- **The model never sees raw time series**, only tool summaries, and does no authoritative arithmetic. Figures in its answers that no tool returned are flagged.
- **Retrieved text is data.** The system prompt says so, and tools cannot control equipment, run code or send anything. The only write is recording a customer's answer.
- **Local only.** The server binds to 127.0.0.1, checks the Host header and requires JSON on writes. There is no authentication: do not expose it to a network.
- **Keys stay in the backend**, from the environment or a git-ignored `.env`.

## What leaves the machine

With a language model enabled: the user's question and the tool results for that question (summaries of the facility's data) go to Google (Gemini) or Anthropic (Claude), whichever is selected. Gemini requests set `store=False`; that does not change how Google may use content under its terms. Without it: only requests for public prices and weather, which carry no facility data. Confirm that a real customer agrees before using their data with the model.

## Adding things

- **A tariff:** a JSON file in `data/tariffs/` (see an existing one). Charge types supported: monthly peak, high-load peak, trailing 12-month peak.
- **A facility:** produce `power_kw.parquet`, `facility.json` and `quality.json` as `ingest/industrial.py` does. `findings.py` and `optimize/scenarios.py` still name this site's heat pumps and meters; generalising that is on the roadmap.
