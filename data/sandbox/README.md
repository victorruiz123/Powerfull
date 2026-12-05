# Energy grid sandbox data

Synthetic, deterministic data for testing grid-load forecasting, flexibility discovery, feeder aggregation, and dispatch logic when online energy-use data is unavailable.

## Files

- `companies.csv`: 12 companies in four nearby geographic clusters and four feeders. Nearby companies intentionally have different sectors and load shapes.
- `machines.csv`: 28 machines with rated power, run-time requirements, operating windows, flexibility classes, and a sample-day dispatch start.
- `load_15min.csv`: 15-minute sample-day load for each company on 2026-01-15. It separates baseline, fixed, must-run, and flexible load and includes upward/downward flexibility estimates.
- `machine_dispatch_15min.csv`: 15-minute machine-level schedule for all 28 machines, including on/off state and flexibility class.

## Modeling notes

- Values are synthetic and should not be treated as measured consumption.
- `must_run` equipment represents safety, thermal, water-quality, or continuity constraints.
- `fixed` equipment follows staffed production or customer-deadline windows.
- `flexible` equipment can move within its earliest-start/latest-finish window, subject to the stated operational constraint.
- `available_flex_down_kw` is the currently running flexible load that could be curtailed or shifted. `available_flex_up_kw` is flexible load not currently running that could be started, subject to its window.
- The sample day is intentionally biased toward realistic morning and evening system peaks, with random noise seeded for repeatability.

## Suggested tests

1. Aggregate `total_load_kw` by `feeder_id` and timestamp to find local peaks.
2. Compare clusters with similar geography but different sector mixes.
3. During a peak interval, curtail flexible load while preserving `must_run_load_kw`.
4. Shift flexible machines into low-load intervals and verify each machine's runtime and window constraints.
