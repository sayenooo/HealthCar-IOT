# HealthCar G5 Charging — source-bound current response new-input (13 Nov 2026)

**Implemented for controlled OSF test recordings, NOT independently validated on EV failures.** Charging is *two different scientific sources and tasks*:

- **Monitoring route added now:** original high-resolution controlled power-quality charging recordings at 100ms, with one fold-bound frozen model per allowed trial and two normalized tasks: current-response monitoring plus nominal +0.1s current expectation.
- **Separate station-risk route NOT implemented yet:** retrospective Chinese charging-post technical-termination risk +30min; the station ID is not a vehicle and a coded termination is not a confirmed battery/inverter fault. No attempt is made to pass station session-risk labels to the monitoring adapter.

## Actual original-source evidence

The original private ZIP `HealthCar_Charging_Research_Experiments_Package(2).zip` matches the pinned SHA-256 **`9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160`**. Independently hashed the ZIP's source Parquet, saved monitoring reference, saved station-risk reference, station-risk original model and historical execution summary against immutable source `EVIDENCE_SHA256.json`. **All five member hashes matched**.

A local strict source-only decoder, from the pinned grid member hash **`e5598a49be5c4584e7c1329a38712ffbb53dc8a7a88cf127e50d1174bf198cd3`**, recovered the *whole* original processed grid: **237,582 rows, 17 columns, 313 source trial IDs**. Of those, **238 approved monitoring trials** correspond to **202,244 100ms snapshots**, with **35,338** snapshots from excluded source trials. This decoded data is **the original preprocessed research grid**, not freshly parsed raw power-quality CSV source files or new external data.

Frozen research archive had already documented 200,966 sequential feature rows and 200,727 scored numeric comparisons; these figures are **not the 202,244 source snapshots**: some snapshots are input-quality/warmup cases, not valid issued forecasts. The archived monitoring output JSONL contains more than one task record per source snapshot. They must not be confused.

Smoke source trace ID `cf63023d81cb5eab`: **515 complete original source rows**, 0.9 to 52.3 source seconds, with **1,024** original archived monitoring/expectation events. This is a source-data checkpoint, not yet a current-branch CLI run.

## New, strictly limited original-source code

- `scripts/read_pinned_charging_grid.py`: read only the exact SHA-pinned original Charging Parquet with 17 known columns; handles both original dictionary pages and plain double precision pages. Requires NumPy, pandas, thrift and system `libsnappy.so.1`. This is **not a generic Parquet decoder**. Prefer PyArrow when available; raw ZIP must already have passed full SHA-256 checks.
- `scripts/charging_current_source.py`: enforce exact **whole original package** SHA-256, selected grid and frozen model member SHA-256; model held-out trial/fold binding, timestamp basis, exact one-trial prefix, numeric source equality and missingness. Source CSV has exactly `trial_id,time_s,current,current_age_s,current_source_s,voltage,voltage_age_s,voltage_source_s`. Any future current, target label, source-station risk code or caller-supplied fitted feature is forbidden.
- `scripts/prepare_charging_current_verified_input.py`: deterministic label-free complete 100ms source snapshots exported for one original trial into a **new** folder. Optional `--limit` chooses the first N source rows, never arbitrarily sampled future windows.
- `scripts/run_charging_current_new_input.py`: verify input against the pinned original grid; safely load **only the pinned fold0–fold3 frozen model** from the trusted archive; call original `ChargingCurrentRuntime` for both causal current tasks; emit two results per source snapshot using `JsonlStream`, atomic complete-count promotion, and SHA-256 summary. Model failure cannot create a successful summary.
- `tests/test_g5_charging_current_new_input.py`: synthetic normal path and fail-closed tests for recalculated-SHA fabricated current values, forbidden future target columns, wrong source/clock/trial/fold, bad model SHA and untrusted ZIP.

Example source-trace smoke commands:

```bash
python scripts/prepare_charging_current_verified_input.py \
  --original-charging-zip "/private/HealthCar_Charging_Research_Experiments_Package(2).zip" \
  --trial cf63023d81cb5eab --limit 30 \
  --output-dir /private/new_current_input

python scripts/run_charging_current_new_input.py \
  --manifest /private/new_current_input/manifest.json \
  --input /private/new_current_input/completed_current_voltage.csv \
  --original-charging-zip "/private/HealthCar_Charging_Research_Experiments_Package(2).zip" \
  --output-dir /private/new_current_scored
```

**Acceptance boundary:** both commands have been committed, but **the actual new frozen model command has NOT yet run on original source in the exact GitHub branch**. Original archive source/codec and CSV input counts were independently checked locally. GitHub Actions CI remains blocked before job steps in the current PR. No engineering or scientific G5/G6 full acceptance is justified yet.

**Next:** exact current-branch original first-trial producer→frozen runtime→reference equality, then all 238 trials; separate station session-risk adapter with explicit outcome-availability history/watermark to avoid future outcome leakage. The shared full five-original-package G5 12/12 run and independent physical EV fault/control validation remain OPEN.


## Read-only original result acceptance, after a real new-input run

The new `scripts/audit_charging_current_new_input_existing.py` independently reopens the immutable original Charging ZIP, verifies all source/input/model/result SHA-256 bindings and compares every **available** newly issued normalized monitoring or +100ms expectation event in the submitted input prefix against the archived original frozen event for the same trial, task and timestamp. It rejects missing/wrong-source events, edited results even when summary SHA is rewritten, and any unexpected available event not documented by the research archive. Correctly unavailable current/expectation states remain explicit and must never be treated as confirmed healthy observations.

```bash
python scripts/audit_charging_current_new_input_existing.py \\
  --original-charging-zip /private/original_charging.zip \\
  --prepared /private/new_current_input \\
  --scored /private/new_current_scored \\
  --audit-output /private/brand_new_current_audit.json
```

**This auditor is implemented but has NOT YET PASSED using newly generated actual branch model results.** It is a numerical source-replay engineering gate, not independent road-EV fault validation. Reference event ZIP streaming is deliberately hash checked; running once for each of 238 trials would repeatedly scan the ~440 MB decompressed archived monitoring result and should be optimized/benchmarked before a full fleet sweep.
