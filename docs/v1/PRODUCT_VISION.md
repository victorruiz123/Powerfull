# Product vision

## The product

An energy consultant for businesses with large electricity bills. It reads their meter data, finds specific problems, explains the evidence, asks what only they can know, simulates changes and puts a price on them.

It is not a chatbot, a dashboard or a price comparison. The test for every feature: does it help someone decide what to do on Monday?

## Who it is for (hypotheses, not validated)

Sites with high electricity spend, real power fees, some flexible equipment and data we can get: plastics and component manufacturing, food, industrial laundries, mechanical manufacturing, refrigerated warehouses, vehicle depots. Company size matters less than those four properties.

## What the first case study taught us

See [OPPORTUNITY_REPORT.md](OPPORTUNITY_REPORT.md).

- The largest item was a **fault** (solar stopped, apparently unnoticed for three months), not optimisation. Continuous monitoring may be worth more than a one-off report.
- Peak shifting, often the headline idea, was modest here and sensitive to controller settings.
- Several recommendations hinge on one customer answer (ventilation requirements, air needs). Asking well is part of the product.
- Data quality was poor in ways the publisher had not flagged. Checking data is part of the value.

## Principles

1. Numbers come from code, never from the language model.
2. Observed, inferred and assumed are shown separately.
3. No estimate without a basis; "not estimated" is an acceptable answer.
4. Advice only. We do not control equipment.
5. Safety and production requirements override savings.

## Where an advantage could come from

Public data and Claude are available to anyone. What is not: reliable analytics on messy industrial data, customers' operating constraints, which advice they accept or reject and why, and measured before/after results. The app already records answers and decisions; it does not yet verify results.

## Long term (unvalidated)

Many sites with known flexible loads could support demand flexibility or local flexibility markets. The app keeps a descriptive register of candidate loads, all marked unverified. Electricity trading, demand flexibility and grid capacity allocation are different things with different rules, and we have not studied the legal feasibility of any. No marketplace is built.
