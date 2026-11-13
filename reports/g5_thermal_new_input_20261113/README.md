# Thermal source-bound new-input checkpoint — 13 November 2026

**Status: IMPLEMENTED, NOT YET ACCEPTED as an original-model end-to-end run.**

The private original `HealthCar_Thermal_Research_Package(2).zip` was locally materialized and independently verified byte-for-byte against the original five-package registry SHA-256:

`6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`.

Inside that original immutable ZIP, the `data/processed/thermal_grid_10s.parquet` member was independently hashed to SHA-256:

`a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe`.

The exact original research package contains **16 frozen `results/models/{CUP2,CUP3,CUP4,CUP5}_h{10,30,60,120}.joblib` member objects**. Their content and the above Parquet are protected by the independently verified whole-ZIP hash; individual per-member identity checks are declared separately in `components/thermal/reference/runtime_sources.json`.

## Code added on Draft PR #14

- `scripts/prepare_thermal_verified_input.py`: reconstruct a **new label-free CSV from a single original source-segment chronological prefix** using pinned completed 10-second input Parquet; preserve actual per-signal source timestamps, ages, and missing input status; attest source hash and original member identity.
- `scripts/run_thermal_new_input.py`: verify exact source ZIP identity, source grid SHA, original source membership, chronology, every submitted scalar/source timestamp, immutable manifest and four horizon model SHAs **before** joblib model loading; invoke original `ThermalSessionRuntime` without retraining or threshold changes; emit four source-separated normalized results/snapshot and SHA-bound summary. Fail closed on invalid input/model/source.
- `tests/test_g5_thermal_new_input.py`: synthetic test coverage for four horizon source identity, the available/unavailable result distinction, altered inputs despite new SHA, prohibited future target columns, changed source-clock/manifest, unsafe model package and failure without accepted output.
- `docs/G5_THERMAL_NEW_INPUT.md`: precise supported source/input boundary and command examples.

This new path intentionally accepts only exact historical **CUPRA source 10-second grid** snapshots (90,579 input rows expected across original four vehicles, not 90,579 distinct EVs). It does **not** reproduce primary raw UDS sensor-to-grid processing, validate another independent EV, or provide thermal fault ground truth.

## Execution limitations / next acceptance criteria

**Do not claim original ZIP inference PASS for this new adapter yet.** The local Python 3.13.5 runtime has no parquet reader (`pyarrow`/ `fastparquet` missing); local package installation attempt could not reach PyPI, and the source-only GitHub Actions run `43380526157` failed before any actionable job steps/log bytes were available; a failed-job rerun did not resolve this. These constraints are different from a numerical model mismatch; the new Thermal actual-model test remains **OPEN**.

Re-run CI with a working runner; require the Python 3.11 and 3.12 synthetic unit tests and Battery checkpoint to pass, and obtain a **source-only** code snapshot at the exact accepted code SHA for local original ZIP validation. Then:
1. Run `prepare_thermal_verified_input.py` and `run_thermal_new_input.py` on a bounded original CUPRA source segment, compare all available results and input-quality states against the original immutable source/reference.
2. Cover all four CUPRA vehicles and all source sessions in deterministic, restart-safe source-local chunks without mixing vehicle clocks.
3. Re-run the complete strict original five-package G5 workflow with per-stage timeout 1800 and a fresh output directory; require 12/12 successful stages plus five output stream hashes/byte counts and readable inventory. **The previous original five-package run timed out in Thermal at 900 s, 355,779/362,316 output records: a FAILED run.**
4. Run a second independent complete five-package job in a fixed documented Python 3.12 environment with sampled RSS and code/source/package versions, then verify exact matched provenance/output.
5. Keep `fully_integrated=false`, `g5_full_acceptance=false` and `g6_independent_ev_acceptance=false` throughout until independent criteria are met.

**Do not publish** any original research ZIP contents, raw UDS logs, model binaries, per-record Thermal results or private execution logs. This report contains only fixed hashes/structural counts and safe engineering status.
