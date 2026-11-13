# HealthCar G5/G6 deep audit: real-run failure, benchmark evidence, and profile integrity

**Audit date:** 13 November 2026. This document separates GitHub CI, a prior real-source partial run, recent code changes, and unverified model/scientific claims.

## Evidence tiers (do not collapse)

1. **Current Draft PR #14 CI** is a Python unit/integration test suite including mocked orchestration and representative event fixtures. A green run is useful for software regressions, *not* new five-original-ZIP inference or physical EV failure detection.
2. [Real original-source offline run report](../g5_real_runner_timeout_20261113/README.md) attests that five exact ZIP SHA-256 archives were accessed from private Library, on a portable Python 3.12.16 environment. Its source-tree snapshot predated this PR and had been locally patched with stream attestations. Execution used a **900-second per-step budget**, and it did **not** finish 12/12.
3. [Earlier complete original-source verification](../full_component_check_20261113/README.md) records a different checkpoint. It cannot replace an end-to-end run on the **latest PR head** with the strict scenario, installed-dependency recording and all new checks.
4. **Independent EV science remains open**. Laboratory IGBTs/bearings/cells, separate CUPRA temperature records, BMW trips, and charging-post sessions cannot be counted as the same EV or independently adjudicated failures. Battery validation issue #6 contains candidate external datasets, none accepted for independent fault diagnosis.

## Exact observed original-source failure

The original-data experiment reports original five-archive hashes matched the frozen registry. Ordered results: Battery PASS; Motor verifier/runtime PASS; Inverter verifier/runtime PASS; Thermal base PASS; **Thermal runtime TIMEOUT at 900 s** after emitting **355,779 of 362,316 expected normalized result rows** to a partial file (90,579 input snapshots across four source vehicles); Charging monitoring/risk PASS; Charging runtime intentionally interrupted by the operator; interface and result adapter BLOCKED. The original runner status was correctly **FAILED**, with no valid successful five-stream attestation.

**Interpretation:** This demonstrates a real offline wall-time/operational bottleneck and fail-closed status. It does not show a Thermal model accuracy drop, a Charging model error, or a dataset provenance failure. The near-complete stream cannot be accepted without the final audit and entire file hashes.

**Implemented response prior to this audit:** the common runner now fails fast at first failing verifier, declaring later stages blocked; default per-stage time budget raised to **1,800 seconds**. The scenario's own default was also raised. **Still missing:** a fresh true original-data run under the updated branch with all 12 stages, five stream bindings and strict inventory PASS. More timeout is a defensible engineering response but not proof that a second run succeeds.

## Confirmed discrepancy repaired during this audit

**Stale profiler default:** the optional `scripts/profile_g5_offline.py` CLI still defaulted to **900 seconds** and the documentation example also used 900. That could have repeated the already observed Thermal timeout despite the main runner using 1,800. Updated both to 1,800 and added an explicit CLI regression test verifying the dispatched child `--timeout` value.

**Profile PASS based on insufficient evidence:** previous optional profiler accepted child exit 0 + a few flags in `summary.json` + any readable RSS sample. A plausible but unaudited success summary could yield `g5_offline_passed` without rechecking the five actual runtime files. The profiler now calls the existing **read-only strict `healthcar.g5_reproducibility.evidence(run_dir)`** before it marks PASS. That reader validates an original passed twelve-stage summary, frozen package SHA, declared installed ML dependency provenance, top-level/inventory summary hashes, and actual five emitted JSONL SHA-256/bytes/record counts. An incomplete/modified run fails closed, even after child exit 0 and a sampled RSS observation. A new regression test explicitly calls the *real* evidence reader against a mocked superficial success summary and requires a failed profile.

**Measurement limits retained:** `sampled_peak_process_tree_rss_bytes` is a periodically polled process-tree RSS quantity, not a precise physical peak. Child processes may exit between samples, and shared pages can be counted more than once. A successful local profile only supports an offline sampled-memory claim, not live inference latency or real EV fault detection.

## Further code-review observations and risks

- The five shared task streams are source/model-specific. The common manifest recognizes 11 task IDs, but its executed Battery path is BMW voltage; laboratory `lab_soh_forecast` is separately researched, not run through the five-stream offline scenario. Strict executed-task checks must remain separate from the global research capability registry.
- Two-run byte equality alone does not measure accuracy. Original input/model/code/Python/dependency provenance is necessary to interpret differences; hardware BLAS/nondeterminism may still require explicit documentation if comparisons disagree.
- Source report ordering and state isolation must be task-specific. Motor may contain distinct records sharing second-resolution timestamps, while Charging session events use post-local reporting watermarks; do not apply one global timestamp/vehicle-identity rule.
- In the runner, `code_sha256` hashes are recorded after the verifier steps. This is acceptable only with a trusted, stable local execution environment; no guarantee is claimed against concurrent source edits or compromised model inputs.
- Repeated full-package model inference is expensive. Performance figures should record Python and package versions, CPU/memory/storage capacity, original-data sizes, per-step wall durations, whether full outputs passed, and provenance of output streams. Never label part-way rows as full throughput or model quality.

## Next acceptance sequence (strictly ordered)

1. Verify latest code's CI, including profiling tests, on Python 3.11/3.12. Keep PR Draft.
2. Stage the **five unchanged SHA-256 verified ZIPs**, pinned environment and a **fresh** work/output directory. Run the current one-command G5 scenario at `--timeout 1800` or the profiled wrapper. If any stage fails, preserve the failure evidence and do **not** report G5 complete.
3. Require 12/12 original stages PASS, all five original `runtime_streams` hashes/bytes/counts, source-aware inventory, strict Battery task exclusion, and final top-level `status=passed` with `g5_full_acceptance=false`. Record private local logs, not GitHub raw results.
4. Execute a second independent original-source run using the exact frozen code/source/dependency environment. Run `compare_g5_runs.py` and record `matched`, `different` or `incomparable` without collapsing those statuses.
5. For the actual G5 goal, implement the **missing new-source input router** through trusted frozen model interfaces, exact asset/session/task/units/clock boundaries, and explicit unavailable/error semantics; a better offline replay by itself is not sufficient.
6. Continue external EV scientific validation independently under Battery Issue #6; currently no accepted independent, dated real-fault cohort with matched controls. Do not mark production/vehicle diagnosis ready.

**Current decision:** PR #14 remains Draft; do not merge based only on green CI or the failed original-source attempt. No scientific claims or acceptance gates changed by this audit.
