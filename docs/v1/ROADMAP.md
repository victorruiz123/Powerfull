# Roadmap

## Built

- Ingest of the industrial dataset with quality treatment and meter hierarchy
- Consumption, peak, equipment, baseload and anomaly analysis
- Ellevio tariff engine (L04L, L04S, L10L, L10S; 2026 and 2027), SE3 prices, energy tax
- Four simulatable measures with constraints and ranges; perfect-foresight bound for heat pumps
- Seven ranked findings with evidence, questions, audit statistics and cited guidance
- Tool-using consultant (Gemini or Claude) with a rule-based fallback
- Seven-page web app; answers and decisions are saved

## Not built or not tested

- Live test of the Gemini and Claude consultants
- Upload of a customer's own data or invoices (the app analyses one fixed dataset)
- Invoice reconciliation
- Grid operators other than Ellevio; reactive power fee
- Guidance on heat pumps, demand limiting, solar and motors; ABB material
- Verification of achieved savings; alerts; forecasting
- Authentication, multiple customers, deployment
- Second dataset to test the detectors

## Next, in order

1. **Run the consultant with real credentials** and read the answers critically.
2. **Find a pilot manufacturer** and ask for 12 months of interval data and one invoice.
3. **Facility import:** CSV upload with column mapping and meter hierarchy; remove this site's meter names from findings and scenarios so facility-level-only data still gives useful results.
4. **Reconcile one invoice** with the cost engine.
5. **Solar and flat-line alerts** as a first continuous feature.
6. Before commercial use: replace or pay for Open-Meteo; confirm reuse terms for the audit database and guidance PDFs.

## Smaller improvements

- Recalculation after an answer takes about 4 seconds; cache simulation results.
- Test the detectors on the UCI steel or HIPE data.
