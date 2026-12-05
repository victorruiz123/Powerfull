# Validation

What has been checked, how, and what has not. Figures from 2026-12-04.

## Checks that passed

| Check | How | Result |
|---|---|---|
| Peaks | Recomputed from the raw Parquet table with pandas only, no project code | 15-minute 591.3 kW (1 Dec 14:00 UTC) and hourly 543.9 kW (21 Nov 08:00 UTC): identical to the app |
| Grid energy | Same | Raw 1,228,639 kWh; app 1,218,958 kWh. The 0.8% difference is the frozen readings we remove (129 intervals) |
| No double counting | Leaf loads sum to site load (automated test); size of the main-board remainder | Remainder is below -5 kW in 0.25% of intervals (median +51.8 kW) |
| No double counting of savings | All measures simulated on one profile | 210,116 SEK together, 210,581 SEK if the single results are added |
| Solar stoppage | Second signal that does not use the solar meter | Midday dip in unexplained load goes from -165 kW to +11 kW on the same date |
| Units | Interval kWh x 4 = average kW; billing on hourly means | Covered by tests |
| Application | All seven pages in headless Edge: desktop, 390 px wide, dark mode; hover, table view, simulator, recording answers and decisions | No console errors; defects found this way were fixed |
| Setup from nothing | `cli setup` in a clean copy (the two largest files copied in; their URLs checked separately) | Succeeds; same results (210,116 SEK on a 2,256,225 SEK baseline) |
| Automated tests | `python -m pytest` | 92 pass. They use a small synthetic site, so they need no downloads or network |

## Method

**Cost.** Monthly bill = fixed fee + power fee (highest hourly mean) + grid transfer (higher rate Nov to Mar, weekdays 06 to 22, Swedish holidays excluded) + energy tax + day-ahead spot price. Excludes VAT, supplier markup (default 0) and reactive power. The Irish wall-clock time is kept when mapped to Sweden.

**Yearly figures.** There is no January to March. The five high-load months take the average of November and December; the other seven take the average of June to October (months at least 90% covered). Solar is estimated separately from a full year of irradiance, because the dead period covers only the darkest months.

**Peak billing.** Lowering one day's peak does not lower the month's fee unless it was the month's highest hour. Moving load in time saves no energy.

## Assumptions and how much they matter

| Assumption | Why it is uncertain | Effect |
|---|---|---|
| Meters `mi_b`, `sb_c`, `hp_a`, `hp_b` read 1000x low | Inferred from the energy balance (fit R² 0.90; fitted factors 952, 589, 1178). Not confirmed by the publisher | If wrong, the solar and heat pump findings fall away |
| Frozen reading = same non-zero value for 2 hours or more | A steady load could repeat | Small; 129 grid intervals removed |
| Production at standby = production equipment below 45 kW | No clear break in the data, only a slight dip around 40 to 60 kW | Compressed air: 35 kW gives 3,908, 45 gives 5,423, 55 gives 6,849 SEK a year |
| Heat pump controller target 510 kW | Chosen after seeing the data | 480: 8,374; 490: 8,440; 500: 18,425; 510: 14,367; 520: 10,533; 530: 7,107 SEK a year. Perfect foresight (impossible in practice) caps peak-fee savings at 31,454 |
| Irish weather proxy for solar | Site location is not disclosed | Hourly correlation 0.64 to 0.70; lost output 31,675 to 35,580 kWh across three proxy sites |
| Energy tax rate | Reduced industrial rate needs eligibility | Standard rate: combined saving 363,367 of a 2,992,524 SEK baseline |
| Tariff choice | The site's subscription is unknown | Combined saving: L04L 2027 210,116; L04L 2026 207,689; L10L 2027 196,758 |
| 2025 spot prices | Future prices will differ | Not quantified |

## Not validated

- **The cost engine has never been compared with a real invoice.** The tariffs were transcribed by hand from published price lists.
- **No saving has been measured.** Every figure is a simulation.
- **Neither the Gemini nor the Claude consultant has run against the live API** (no key on this machine yet). Both are tested with the real SDK against a simulated server only. In particular, whether Gemini accepts all the tool definitions is unconfirmed.
- The offline consultant is keyword rules, not language understanding.
- Detectors have been tried on this one facility only.
- Engineering guidance covers compressed air and fans only. The heat pump finding rests on audit statistics, and the solar finding on the site's own data, with no guidance passage behind either.
- Machine states are inferred from power alone; there is no status signal to compare with.
- The check on figures in model answers flags numbers not found in tool results. It cannot tell whether a number is used in the right context.
- Accessibility has not been tested with a screen reader.
