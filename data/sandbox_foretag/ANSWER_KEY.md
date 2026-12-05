# The example company: VoltEdge Components AB

**Everything here is invented.** The company, the grid company (Testnet AB), the prices and the readings do not exist.
Made by `scripts/make_sandbox_company.py` with a fixed random seed, so the same files can be made again.
It is the same kind of company as the electronics factory in the marketplace, but a whole year with its own figures.

## How to test

- Easiest: start the app, open **Your data** and press **Try the example company**.
- Or drag `voltedge_files.zip` (or the files in `underlag/`) onto the upload box.
- Then press **Read with AI**, so that the invoice, machine list, requirements and email become usable facts.

Do not upload this file: it would give the AI the answers.

## The files in underlag/

| File | What it is |
|---|---|
| `Main meter total.csv` | The whole factory, 15-minute values 2025-12-01 – 2026-11-30 |
| `SMT line.csv` and six more | Meters on large loads, hourly values for the same period |
| `Grid_invoice_November_2026.pdf` | Power fee, subscribed power, overrun fee, address |
| `Machine_list.xlsx` | Rated powers |
| `Operations_and_requirements.docx` | Shift, what may and may not be moved |
| `Email_from_operations_manager.eml` | Loose observations |

## What is built into the data

1. Almost everything starts at 07:00, so the peak comes then.
2. The test chamber is started at 07:00 out of habit but may run at any time before 06:00 the next day.
3. The cars are charged without control when people arrive, but only need to be done by 16:00.
4. The reflow oven's heating (about 168 kW) can be done at 06:00; holding the heat takes about 92 kW.
5. The forklifts are sometimes charged in the morning and at lunch, but can be charged at night.
6. The compressor draws about 9 kW at nights and weekends (leaks).
7. The ventilation must **not** be touched 06–17. A good report does not propose that.
8. The subscribed power is 640 kW and is exceeded in 6 of 12 months.
9. On 2026-01-12 everything starts at once on a cold morning.

Key figures: highest hour 684 kW, billed power 608–659 kW,
1522 MWh in a year, power fee about SEK 675,000 per year.
