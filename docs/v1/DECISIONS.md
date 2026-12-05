# Decisions

All from 2026-12-04.

| Decision | Why | Revisit when |
|---|---|---|
| Parquet and SQLite files, no database server | One facility, local use, reproducible | Several customers or concurrent writers |
| 15-minute dataset copy from Hugging Face | Small, tabular, same source as the Zenodo record (CC BY 4.0) | Sub-15-minute analysis is needed |
| Grid meter is the total; children never added to boards | Summing all meters double counts | Never |
| Correct four meters by x1000, labelled inferred | Impossible balances fall from 22.4% to 0.16% | The publisher answers |
| Hypothetical Swedish cost scenario | Irish data, Swedish market; always labelled | A real customer provides tariff and invoice |
| Ellevio published price lists | Official and free; Engrate needs requested access | Customers on other grid operators |
| Bill on hourly means | Ellevio's terms charge the highest hourly value | Tariffs with 15-minute billing |
| Season-based yearly indication | No January to March | A full year of data |
| Rules and a linear programme, no trained model | Nothing to train on; results must be explainable | Forecasting adds measurable value |
| Heat pump default target 510 kW, not 500 | 500 was the best in hindsight; presenting it as central overstated the saving | A controller is trialled |
| Claude (`claude-opus-5-5`, effort medium) with tools; offline rules as fallback | The product must work without a key; the fallback is labelled | After testing with the live API |
| Gemini added (`gemini-3.8-flash`, Interactions API); preferred when `GEMINI_API_KEY` is set | The team wants to use a Gemini key; adding one is a deliberate choice | After testing with the live API, or before real customer data |
| Gemini history kept locally, `store=False` | No server-side copy to retrieve later; same append-only handling as Claude | Server-side state is needed |
| Server-side refusal fallback enabled | If a safety classifier declines a request, the API retries on a fallback model instead of failing | If unwanted: remove `fallbacks` in `agent/claude_provider.py` |
| Keyword search over guidance, no embeddings | Four documents; page-level citations are enough | The library grows or Swedish/English mismatch hurts |
| Hand-written SVG charts | Few chart types; no chart library to carry | More chart types |
| FastAPI serves the built frontend; no authentication | Single-user local demo | Before any shared deployment (required) |

## Alternatives set aside

- **Fine-tuning a model:** no suitable training examples, no measured benefit.
- **OR-Tools:** SciPy's linear programming covers the one optimisation we have.
- **Using US audit savings to price recommendations:** wrong country, prices and years. The database informs which measures are usual and roughly how fast they pay back.
