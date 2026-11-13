# HealthCar — additional original-source Battery offline checkpoint (13 November 2026)

## Evidence scope

This checkpoint is a **local, original-source execution independent of GitHub CI fixtures**, using the original private Library archive `HealthCar_Battery_Completed_Research_Package(2).zip` in a controlled Python 3.12 environment. It exercises the numerical source-to-window and **original immutable packaged `StreamMonitor` frozen-model code** on **all eight** BMW historical research trips. It also serializes newly derived, versioned input CSVs and independently re-reads them against their original raw 0.1-second bins.

**It does NOT execute the latest-branch `prepare_bmw_verified_input.py` / `run_bmw_new_input.py` as subprocesses.** Those exact two commands and the newly introduced eight-trip wrapper still require a dedicated genuine-original-archive run. Do not treat this checkpoint as a new complete G5 result or as physical EV failure validation.

### Measured original-source results

- Complete original Battery ZIP SHA-256 verified against the frozen registry: `e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6`.
- Each original source CSV verified against both its original Git blob SHA-1 and its source-manifest SHA-256; eight original `.joblib` entries verified against internal `EVIDENCE_SHA256.json` before loading.
- Exactly **55,843 original raw source rows**, finite, 0.1-second source clock, 100-sample complete windows; **555** original completed 10-second windows. Source-incomplete tails were deliberately excluded. No extrapolation or resampling to fill a missing bin.
- Fresh CSVs of completed-window means were written locally for all eight historical trips and **re-read**, all seven channel means matching the source-derived group means within the newly defined tolerances.
- Original packaged `StreamMonitor` original-source code (specifically `cols`, `estimate`, `StreamMonitor` from the verified immutable ZIP) applied the eight original frozen model objects (four context Ridge, one electrical Ridge, two Random Forest and one additional context Ridge; full table below) to the source-derived windows.
- **547/547 scored original frozen-model predictions** agree with the original `battery_monitoring_replay.csv` at absolute tolerance 1e-9 V; maximum absolute deviation `5.684341886080802e-14 V`.
- **All original research `status`, `review` and `notification` flags match their frozen replay reference**. Six original research notifications were observed, which are **voltage residual review signals, not fault outcomes**.

| Trip | Raw source rows | Complete windows | Scored predictions | Frozen model |
| --- | ---: | ---: | ---: | --- |
| TripA01 | 10,090 | 100 | 99 | context_ridge |
| TripA03 | 6,706 | 67 | 66 | context_ridge |
| TripA04 | 4,124 | 41 | 40 | context_ridge |
| TripA13 | 7,160 | 71 | 70 | context_ridge |
| TripA14 | 6,946 | 69 | 68 | context_ridge |
| TripA17 | 6,687 | 66 | 65 | electrical_ridge |
| TripA18 | 8,808 | 88 | 87 | random_forest |
| TripA24 | 5,322 | 53 | 52 | random_forest |
| **Total** | **55,843** | **555** | **547** | **Eight frozen artifacts** |

Only aggregate audit results were recorded here. Do not publish the generated raw-input files, complete measured values, frozen model blobs, per-window predictions or runtime logs.

## New reproducibility acceptance CLI in Draft PR #14

`scripts/verify_bmw_new_input_end_to_end.py` now coordinates the **actual branch versions** of:
1. `scripts/prepare_bmw_verified_input.py` to reconstruct and attest original-source 10-second means for each trip.
2. `scripts/run_bmw_new_input.py --verify-original-raw-windows` to independently verify their source lineage and run the frozen scoped model.
3. Checks the serialized result-stream SHA-256, exact full original reference `status`/`review`/`notification`, observed source voltage and `expected_voltage_v` within 1e-9 V, and the presence of provenance flags.
4. Only reports success after **all eight** original trips pass. Failure is `do_not_consume=true`; the entire run directory stays private.

The wrapper itself is covered by **synthetic CI tests**, not a genuine eight-trip orchestration execution in this checkpoint. To run with the private source archive, use:

```bash
python scripts/verify_bmw_new_input_end_to_end.py \
  --original-battery-zip "/path/to/HealthCar_Battery_Completed_Research_Package(2).zip" \
  --output-dir /path/to/brand-new-eight-trip-acceptance
```

## Scientific and engineering boundaries

- Eight recorded trip IDs **are not eight independently identified physical EV VINs**.
- Using the same historical trips and saved original models is a **replay consistency check**, not an independently held-out prospective field test or fault recall result.
- This is **Battery only**; the five-component G5/G6 original-package run, source-aware adapters for Motor/Inverter/Thermal/Charging and two-run reproducibility remain OPEN.
- Battery fault and external validation issue #6 remains OPEN. A review notification is not a confirmed failure; physical failure probability remains unestablished.
