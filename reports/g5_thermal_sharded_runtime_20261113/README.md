# Thermal 362,316 source-aware result pathway — verified reference inventory and new fail-closed sharding code

**Checkpoint: 13 Nov 2026. Implementation is committed; actual complete new 362,316-record run is NOT yet executed or accepted.**

## Independently verified original archive acceptance counts

An offline local script inspected the exact SHA-pinned original Thermal ZIP (`6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`) and separately verified SHA-256 for each archived `results/source_audit.csv`, `results/input_quality_log.csv`, and `results/healthcar_common_results.jsonl` against the original embedded `EVIDENCE_SHA256.json`. It counted the complete archived records **per actual source vehicle**; no model output was invented and the original research ZIP was not uploaded.

| Original CUPRA vehicle | Original 10s snapshots | Source segments | Expected four-branch normalized results | Archived available model predictions | Archived source-quality rows |
|---|---:|---:|---:|---:|---:|
| CUP2 | 27,109 | 463 | 108,436 | 43,906 | 12,743 |
| CUP3 | 6,958 | 158 | 27,832 | 12,043 | 3,051 |
| CUP4 | 34,934 | 636 | 139,736 | 64,693 | 14,229 |
| CUP5 | 21,578 | 426 | 86,312 | 48,566 | 6,162 |
| **Total** | **90,579** | **1,683** | **362,316 expected** | **169,208 archived** | **36,185 archived** |

Historical original common output contains **205,393** records, exactly `169,208` available forecasts + `36,185` source-quality outputs. The planned new Thermal runtime produces four normalized result **states** per source snapshot; **362,316** is an expected count, not the older archive's number of evaluated forecasts.

## Code advanced in Draft PR #14

1. `src/healthcar/g5_streaming.py`: bounded-memory, atomic `.partial` → final JSONL promotion only after correct expected count; streaming SHA-256, bytes and record count. A model/IO error leaves no accepted final stream.
2. `scripts/run_thermal_new_input.py`: now uses `JsonlStream` to emit each original source-bound four-horizon event without collecting a growing Python list or building an all-results JSONL byte string. A new `failure.json` with `do_not_consume=true` records an interrupted or invalid run; final `summary.json` exists only on complete success.
3. `scripts/verify_thermal_saved_replay.py --asset CUP2|CUP3|CUP4|CUP5`: four independent source-scoped original runtime verifier options; each checks actual immutable source/model package, historical available reference equivalence and source-quality rows, plus results SHA. It can use the existing strict SHA-pinned grid decoder when the Parquet reader is unavailable.
4. `scripts/assemble_thermal_verified_shards.py`: verifies **all four** reports and original per-source snapshot/session **and exact per-vehicle reference/quality counts**, source and output hashes, identity, strict frame/availability/notification counts. Only then concatenates complete files and binds final digest. Failure leaves no accepted assembled result.
5. `scripts/run_thermal_sharded_replay.py`: optional one-command original four-source research runner; each historical source subprocess has its own maximum timeout (≤1800s); stops on any failure; invokes the strict assembler only after all four independent original replay steps exit successfully. It is **not yet integrated as a replacement for the existing original 12-stage five-component runner**.
6. Tests: `tests/test_g5_streaming.py`, `tests/test_assemble_thermal_verified_shards.py`, `tests/test_run_thermal_sharded_replay.py`, plus new abort/partial-stream tests in `tests/test_g5_thermal_new_input.py`. **Nine** locally executed isolated stream/assembly synthetic tests passed in the private container; the new GitHub source code and full synthetic suite remain unverified on hosted CI because Actions jobs are currently not allocated runners.

[Runbook](../../docs/G5_THERMAL_SHARDED_REPLAY.md) contains the exact independent source command and expected outputs. `G5_THERMAL_NEW_INPUT.md` remains the source-aware original segment input contract.

## Strict status / remaining critical work

- **Historical original frozen numerical Thermal replay** independently matched **169,208/169,208** earlier archived available predictions on the verified original source grid; this is a separate, true original-data model consistency checkpoint.
- **New complete 362,316 normalized runtime:** **NOT PASS / NOT YET EXECUTED**. Synthetic tests of streaming/shard assembly do not establish original-source model execution.
- **Full five-component G5 original-package stage 12/12:** OPEN. The earlier 900-second Thermal verifier timed out at 355,779 of 362,316 output records. The new per-vehicle approach may avoid this in the future but has not been exercised with all five source packages.
- **G6:** Two independent original five-component run comparisons, RAM/time profiling, restoration after timeout, and independent original physical EV fault/control validation remain OPEN.
- **GitHub Actions:** latest Draft PR checks continue to fail before executing jobs (`runner_id=0` and empty step arrays in prior inspected jobs), and cannot be reported green. This is an external CI allocation blocker, not a proven model failure.
- Original four CUPRA vehicles have valid physical temperature recordings, but no adjudicated future cooling-system fault labels in this evidence. Never infer independent fault recall or merge cars with unrelated other-component research sensors.

**Do not merge PR #14 into main or change full acceptance flags based on this checkpoint.**
