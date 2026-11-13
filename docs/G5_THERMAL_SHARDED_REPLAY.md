# G5 Thermal — bounded original four-CUPRA source-shard replay

**Status: implementation committed; genuine 362,316-result sharded runtime remains unexecuted, not PASS.** This workflow may replace the one long original Thermal verification step only when all four source-scoped replays and exact output counts pass.

## Run with a verified extracted original research archive

Use a fresh output location, Python 3.11/3.12 and required runtime dependencies. The original package must be the SHA-256 approved `HealthCar_Thermal` research ZIP, safely extracted as `HealthCar_Thermal/`.

```bash
python scripts/run_thermal_sharded_replay.py \
  --package-root /private/extracted/HealthCar_Thermal \
  --output-dir /private/brand-new-thermal-shards \
  --per-asset-timeout 1800
```

The runner invokes `verify_thermal_saved_replay.py` four times, with `--asset CUP2`, `--asset CUP3`, `--asset CUP4`, and `--asset CUP5`. Each subprocess independently checks the original source/model package, causal quality states and every corresponding archived available result. When no general Parquet engine is installed, the verifier uses **only the SHA-bound original Thermal 10-second grid** via `read_pinned_thermal_grid.py`, not a reader for arbitrary files.

The new `assemble_thermal_verified_shards.py` requires **all four** successful individual source reports, original complete event streams, SHA-256, source identity/clock separation and consistency of the entire pinned source manifest. It accepts no incomplete reference coverage. It requires exact aggregate invariants: **90,579** source snapshots, **1,683** original recording segments, **169,208** historical label-eligible predictions, **36,185** original source-quality cases, and **362,316** normalized results. It writes a final byte-for-byte SHA-256 binding in the private `thermal_aggregate.json`.

A missing, modified, or timed-out shard cannot become a successful global result. An incomplete `.partial` is not accepted. The runner keeps per-asset logs and outputs local to the user's research environment; do not upload raw sources, model binaries or per-record results to GitHub.

## Separate evidence gates

- The earlier real **169,208/169,208 original historical numeric replay** validated original label-eligible predictions. It **did not** validate the new full 362,316-result source-aware stream.
- The new `run_thermal_new_input.py` now produces each result with bounded-memory streaming, then requires an exact record count before promoting the `.partial` file. It still needs actual original-source execution as a separate test.
- The shard runner, assembler and stream writer have **synthetic/local fail-closed tests**, not a real four-source sharded replay PASS. Current GitHub CI has no executable runner assigned; do not label it PASS.
- Five-source original G5 12/12 and two independent G6 reproducibility runs remain **OPEN**, even if one Thermal replay passes.
- Historical temperature replay is not independent field-fault validation or an authorization to merge physically separate cars and laboratory devices into one EV health score.

See `scripts/run_thermal_sharded_replay.py`, `scripts/assemble_thermal_verified_shards.py`, and `tests/test_assemble_thermal_verified_shards.py`.
