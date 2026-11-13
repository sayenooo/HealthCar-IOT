# Deep G5/G6 code review — executable gates and research truth (13 Nov 2026)

This addendum supplements [the comprehensive evidence audit](README.md). It is a code review, not a newly executed original five-ZIP verification or external EV experiment. GitHub CI for commits in this addendum must be checked separately. Never infer model scientific success from green unit tests.

## Confirmed implementation defects and corrections in Draft PR #14

### CR-01 — Missing installed dependency provenance (G6 comparability)
**Previous behavior:** the two-run comparator checked frozen source ZIP digests, original code SHA map, manifest SHA, Python interpreter and output JSONL bytes, but **not actual installed ML package versions**. Differently configured environments could be reported as directly comparable, even if NumPy/scikit-learn/SciPy changed.

**Correction:** the original twelve-step runner now records actual installed distributions: `numpy`, `pandas`, `scipy`, `scikit-learn`, `joblib`, `pyarrow`, `threadpoolctl`. The comparator rejects missing versions and reports `incomparable` when versions differ. Tests synthesize both drift and missing provenance. This does **not** freeze hardware, BLAS threads, driver versions or arbitrary environment variables; comparisons remain a scoped software claim.

### CR-02 — Manifest task registry != tasks actually executed (G5 completeness)
**Previous behavior:** manifest `supported_tasks` included the Battery `lab_soh_forecast` task, but `scripts/verify_battery_saved_replay.py` emits only `voltage_monitoring` into the actual original G5 Battery runtime JSONL. The scenario required each observed task to be a **subset** of advertised tasks, so a required runtime task could disappear while a self-consistent five-stream attestation still passed.

**Correction:** the scenario exposes `tasks_not_executed_by_scenario.battery=["lab_soh_forecast"]` and requires exact expected observed task sets for all five source-bound runtime streams, after excluding the expressly unexecuted laboratory SOH task. Scenario test fixtures no longer insert a fake NASA SOH record into BMW output. Two regression tests simulate (1) omission of a required Charging task with fully refreshed self-hashes and (2) insertion of laboratory SOH as an apparently valid Battery stream. Both must give top-level `failed`, `do_not_consume`; remove downstream `report.md` after late rejection. This is **five source/component paths**, not evidence that all eleven task IDs were run. The original G5 manifest remains a registry of source-compatible tasks and is not an executable promise for each task.

### CR-03 — Single run counted as a two-run comparison (G6 replay correctness)
**Previous behavior:** `compare_g5_runs.py` CLI refused identical directory paths, but `healthcar.g5_reproducibility.compare(a, a)` did not. Library users could obtain `matched` by comparing one run against itself.

**Correction:** the API now rejects identical resolved paths as not independent. Direct-API regression test added. A meaningful reproducibility result still requires two genuinely separate original-package executions, not just copies of one directory.

## Safety and reliability limitations deliberately not claimed closed

- Original five-ZIP model execution for the newly modified G5 script remains **unverified by this review**. The repository has earlier full original-source verification evidence, but a prior checkpoint is not proof for new code changes.
- Original-runner SHA-256 bindings protect changes **after** the trusted original runner has produced its own outputs. They do not independently prove truthful scientific labels or malicious simultaneous modification of the verifier itself. Treat package/code provenance and trusted execution environment as prerequisites.
- Exact stream-byte agreement validates **engineering determinism of source-bound replay**. Two identical wrong predictions still produce identical files; this is not accuracy, calibration, anomaly recall or EV field validation.
- The optional profiler reports **sampled process-tree RSS**, not exact peak RAM. Process-tree enumeration may miss short-lived children; shared pages may be double-counted. Memory claims require an actual full original-package run on recorded hardware.
- Some chosen models are not the strongest evaluated baseline: Battery BMW voltage MAE 1.420 V vs alternative Ridge 1.143 V; Motor +300s vibration MAE 0.04732 vs baseline 0.04069. Motor Paderborn vibration-only macro F1 0.748 vs frozen fusion branch 0.619 requires protocol/selection rationale; do not select using viewed outer-test labels.
- Inverter A improvement 1.9%, Thermal A 2.1%, Charging current A 1.54% are below their 5% incremental-improvement gates; these components can still provide **bounded research functionality**, not the claim that ML improved each metric.
- Battery NC2023 347 EVs remain development data. Independent dated fault/control evidence and compatible physical-EV transfer are not supplanted by the GitHub pipeline. Charging technical termination-code risk is **not** physical failure probability, and its stations are seen in training.

## Next executable engineering milestone: source-aware new-input router (not yet implemented)

A valid first milestone is a deliberately narrow **approved-source completed-window replay** with a frozen model, not arbitrary live EV telemetry. A versioned input manifest should explicitly include:
`schema_version`, `component`, `task`, `source_family`, `physical_asset_type`, `asset_id`, `session_id`, `time_basis`, `units/schema`, `input_sha256`, `frozen_artifact_sha256`, `model_version`, and `source_approval`.

The router must (1) admit only compatible source/task pairs via an allowlist, (2) validate the original model and input provenance before deserializing a trusted artifact, (3) preserve source/session-specific causal state and clock semantics, (4) call the **existing** component runtime without re-fitting, (5) generate the versioned result API with explicit `unavailable` for missing data and no invented EV-wide score, and (6) separately report unsupported tasks and scientific transfer gaps. A single shared numeric clock must **not** reject legitimate Motor same-second distinct records or convert unknown timezone clocks to UTC.

Suggested minimum tests: source mismatch, wrong task/domain/model/fold, unavailable missing input, repeated record, reversed/late clock, model exception rollback, no future target leakage, compatible input replay, source-isolation under interleaving, artifact checksum mismatch and new-run output immutability.

## Evidence closure checklist

1. Green CI for the **latest exact commit**, including Python 3.11/3.12 and Battery; tests alone establish neither hardware run nor generalization.
2. Full G5 on five original SHA-verified archives, resulting in complete original-runner and independent inventory evidence and exact observed task sets.
3. New-input router accepting at least one truly new supported **source-domain** input sequence through a trusted frozen model, with a versioned provenance record and negative tests.
4. Second original-archive execution from scratch, run comparator `matched` or explain `different`/environment drift; record Python/package versions, real hardware and performance limits.
5. Scoped demonstration of each available result, unavailable input, notification, and deliberately unsupported path.
6. Separate independent physical-EV science validation under issue #6 before asserting fault prediction or diagnosis.

**Merge recommendation:** keep PR #14 Draft until reviewed and actual original archives exercised. Keep G5 integration and G6 scientific acceptance statuses explicitly open.
