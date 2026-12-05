# Initial opportunity report

Case study: one anonymised manufacturer in Ireland, meter data 22 May to 31 December 2025 (219 days). Prepared 2026-12-04.

**Read this first.** The consumption is real. The money is a *hypothetical Swedish scenario*: the Irish load profile priced with 2025 SE3 day-ahead prices, Ellevio's 2027 L04L grid tariff and the reduced industrial energy tax, excluding VAT. Nothing here is a verified saving. Nobody from the site has been asked anything.

## The site in numbers

| | |
|---|---|
| Bought from the grid in the measured period | 1,219 MWh |
| Highest hourly power (what the grid fee is set by) | 544 kW, 21 November 08:00 |
| Average power divided by highest 15-minute power | 39% |
| 12-month cost indication in the scenario | 2.26 million SEK |
| of which grid power fees | 560,000 SEK |
| Energy bought per year (indication) | 2,080 MWh |

*kW is how fast electricity is being used; kWh is how much was used. A grid "power fee" charges for the highest kW in a month, so one bad hour can set the price.*

## What we found

| # | Finding | How sure | SEK per year, central (low to high) |
|---|---|---|---|
| 1 | Solar panels stopped producing on 30 September | High | 162,000 (121,000 to 162,000) |
| 2 | A large extraction fan runs at one speed regardless of production | Medium | 29,000 (14,000 to 46,000) |
| 3 | Heat pumps add to the winter peaks that set the power fee | Medium | 14,000 (11,000 to 31,000) |
| 4 | Compressors keep working while presses are at standby | Medium | 5,000 (3,000 to 8,000) |
| | **All four simulated together** (overlaps counted once) | | **210,000, about 9% of the cost indication** |

The total is simulated, not added up. It corresponds to about 433 MWh less bought from the grid per year, out of 2,080 MWh. Most of that is restored solar production rather than lower consumption. We publish no CO2 figure because we have not sourced an emission factor.

### 1. The solar array stopped

- **Seen:** the solar meter's last output was 30 September 09:15. Before that it averaged about 1,420 kWh a day.
- **Checked a second way, without the solar meter:** the midday dip in unexplained grid load disappears on the same date.
- **Do:** open the inverter portal, check breakers and isolators. This is cheap to investigate.
- **Could be wrong if:** it was switched off on purpose, or the meter correction in "Data problems" below is wrong.

### 2. Constant-speed extraction fan

- **Seen:** it draws about 32 kW whenever it is on, and used 133 MWh in 217 days.
- **Do:** have the ventilation assessed. If airflow may safely vary, fit a variable speed drive.
- **Safety first:** extraction protects workers. A required airflow rules this out, and the app sets the finding aside if the customer says so.
- **Evidence from elsewhere:** US energy auditors recommended a speed drive 3,323 times (since 2010); 31% were implemented; median payback 1.5 years.

### 3. Heat pumps at peak time

- **Seen:** in the 25 highest hours the heat pumps drew about 94 kW of 523 kW.
- **Do:** trial a demand limit that holds them back briefly and lets them catch up.
- **Caution:** the result depends strongly on the chosen limit (7,000 to 18,000 SEK a year across 480 to 530 kW), and the best limit is only known afterwards. This shifts energy and saves none. Temperature limits are unknown.

### 4. Compressed air at standby

- **Seen:** with production at standby the compressors still ran 77% of the time, at about 20 kW.
- **Do:** a leak test during the next standby period, then repair, isolate or time-switch.
- **Evidence from elsewhere:** the most common audit recommendation in this area (repairing leaks) was implemented in 72% of 4,890 cases, with a median payback of about four months.

### Worth checking, no saving claimed

- **Grid subscription.** For this load shape, L04L costs about 54,000 SEK a year less than L04S. We do not know what the site pays today. The high-voltage tariffs look cheaper still, but need a high-voltage connection.
- **Sundays.** A typical Sunday draws 130 kW, while the site once ran a whole week (Christmas) at 49 kW.
- **Metering.** About 23% of load in the highest hours has no sub-meter.

## Data problems we found

- Four meters appear to read 1,000 times too low (solar, a solar board, both heat pumps). We correct this. It is our inference, not confirmed by the data publisher: physically impossible energy balances fall from 22.4% to 0.16% of intervals.
- Stalled sensors repeat one value while still marked reliable. We remove such runs.
- No January to March, no production log, no temperatures, no machine status signals.

## Which customers to talk to first (a hypothesis)

US audit data suggests where electricity bills and demand charges are large. Median figures per site:

| Industry | Assessed sites | Demand charges as share of bill | Share of measures implemented | Median payback |
|---|---|---|---|---|
| Primary metals | 244 | 30% | 42% | 0.9 years |
| Food | 641 | 25% | 45% | 1.1 years |
| Plastics and rubber | 566 | 26% | 46% | 1.0 years |
| Chemicals | 415 | 29% | 46% | 1.2 years |

This is **not** evidence of demand for our product. It is US data, from sites that chose to have an audit, with savings estimated by assessors.

## What to do next, in order

1. **Get one Swedish manufacturer** to share 12 months of hourly or 15-minute consumption and one grid invoice. This tests the cost engine against a real bill and replaces the hypothetical scenario.
2. Ask them the questions in the app (solar, ventilation, compressed air, heat pumps, subscription). Record what they reject and why.
3. Measure before and after one low-cost action to produce the first verified saving.
