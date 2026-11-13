# G5 original-data offline runner — real 900-second bottleneck and fail-fast fix

**Executed 13 November 2026 in the current research container; not fixture CI.** The original data and model ZIPs were recovered from the project owner's private ChatGPT Library (not uploaded to GitHub). Portable Python **3.12.16** with the pinned integration requirements and a **source-code snapshot bundled in the existing G5 offline kit** was used. This source snapshot predates PR #14; the temporary working copy was locally patched with the new output-stream SHA-256/byte/record binding, and the five immutable ZIPs were left unchanged.

## Real input provenance

All five original research packages were physically acquired and verified against `components/research_packages.json` SHA-256 **before** execution:

| Component | Original archive SHA-256 |
|---|---|
| Battery | `e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6` |
| Motor | `d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472` |
| Inverter | `5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343` |
| Thermal | `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4` |
| Charging | `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160` |

**Exact execution:** the original `scripts/run_component_checks.py` with `--packages-dir` pointing at all five original ZIPs, `--work-dir` fresh and `--timeout 900` per stage, in portable Python 3.12.16.

## Real outcome: FAILED, for a measurable timeout

| Ordered original stage | Outcome | Evidence |
|---|---|---|
| `battery` | **PASS** | Original BMW saved/runtime verifier |
| `motor` | **PASS** | Original Motor verifier |
| `motor_runtime` | **PASS** | Original Motor runtime replay |
| `inverter` | **PASS** | Original IGBT verifier |
| `inverter_runtime` | **PASS** | Original IGBT runtime replay |
| `thermal` | **PASS** | Original CUPRA thermal base/export verifier |
| `thermal_runtime` | **TIMEOUT** | At 900 seconds, **355,779 / 362,316** normalized runtime results had been emitted to a **partial-only** file; only **6,537** were left. **No complete Thermal result or full reference comparison exists for this run.** |
| `charging_monitoring` | **PASS** | Original Charging monitoring verifier |
| `charging_session_risk` | **PASS** | Original charging event-risk verifier |
| `charging_runtime` | **INTENTIONALLY INTERRUPTED** | The experimenter terminated the still-running stage after the Thermal timeout had already rendered the 12-step run unable to pass; do not interpret as a source/model failure |
| `interface` | **BLOCKED** | Upstream run incomplete |
| `result_adapter` | **BLOCKED** | Interface unavailable |

**Original runner wrote `status=failed` with twelve ordered stage statuses.** There is **no** valid `runtime_streams` whole-run binding and **NO** G5 12/12 success claim from this run. No original ZIP, full telemetry stream, individual ID, model binary, or partial output was added to GitHub.

At the timeout point the partially computed Thermal output contained **98.196%** of the expected rows (355,779 / 362,316); that percentage is **NOT** a model quality, accuracy or acceptance metric. Four original source CUPRA recordings contain **90,579** input snapshots; each snapshot emits monitoring plus 30/60/120-second forecasts, with source-limited experimental semantics.

## Fixes implemented on PR #14 (CI required; no claim of fresh original-source pass)

1. **Raise default stage timeout from 900 to 1,800 seconds**, using the supported offline-only `--timeout 1800` limit; never confuse wall-clock runtime with EV prediction horizon, inference latency, or live response deadline.
2. **Fail fast after the first non-PASS stage** in the original full runner. Previously, after the expensive Thermal timeout, the runner needlessly executed Charging monitoring, risk, and its expensive source replay even though the complete run was already irrecoverably failed. New behavior retains declared later stages as explicit `blocked`, and no skipped stage can count as `passed`.
3. Preserve the previously implemented **five-runtime output stream bindings** (SHA-256 + exact byte size + record counts in original run summary) and strict post-run source-aware inventory.
4. Add mocked orchestration regression tests for `failed` and `timeout` fail-fast behavior, successful full-step dispatch, and new 1,800-second default.

**Next required evidence**: re-execute on the same five original packages with `--timeout 1800` using a **fresh output directory**, then require **12/12 true passed stages**, all five bound runtime streams, source-aware report, recorded runtimes/hardware and no false single-EV health score. This second full original-package execution has **not occurred** in this evidence note.

**Scientific status unchanged:** `fully_integrated=false`, `g5_full_acceptance=false`, `battery_g6_independent_physical_ev_accepted=false`. This is an actual observed engineering robustness finding, not independent EV health/fault validation.
