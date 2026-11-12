# Thermal inference integration — 12 November 2026

The frozen Thermal models now emit the common result contract directly from causal, completed 10-second snapshots. Monitoring assesses the previous snapshot's 10-second prediction; separate forecasts target 30, 60 and 120 seconds. Each pinned recording segment has independent temperature history, pending prediction and alert state.

No models, parameters, thresholds or research acceptance gates were changed. Original import hashes are preserved; the model module now creates output directories only during explicit execution, so inference imports are read-only.

## Verified scope

| Item | Result |
|---|---:|
| Physical source vehicles | 4 CUPRA Born |
| Recording segments (not asserted to be trips) | 1,683 |
| Input snapshots | 90,579 |
| Runtime task results | 362,316 |
| Available runtime results | 214,891 |
| Unavailable runtime results | 147,425 |
| Archived available results matched | 169,208 / 169,208 |
| Original input-quality records checked separately | 36,185 / 36,185 |
| Additional causal forecasts outside the evaluation subset | 45,683 |
| Notifications | 206 |
| Original independent Thermal checks | 125 passed |
| Root regression suite | 422 passed, including 75 new Thermal cases |
| Full offline component workflow | 11 / 11 steps passed |

All 90,579 feature-quality states match: 54,394 `ok`, 8,228 `warmup`, and 27,957 `insufficient_data`. The original 169,208 available references comprise 51,709 monitoring assessments and 117,499 forecasts. Numerical comparisons use absolute tolerance `1e-9`; metadata, recommendations and flags match exactly.

The archived evaluation subset requires an observed future temperature span. The runtime cannot consult future availability, so it issues 45,683 additional forecasts from valid current prefixes, including cases without a complete future evaluation span. These are **not additional validation samples** and do not establish accuracy. Legacy feature-quality events are checked separately because an unavailable current feature vector can coexist with a valid delayed monitoring assessment.

The standalone replay and the common-runner replay produce the same runtime-stream SHA-256. Original source/model hashes are checked before deserialization; exact pinned archive identities and executed repository code hashes are retained in the evidence files. Source bindings include each segment's raw temperature start and first/last grid timestamps, derived from the pinned raw temperature timeline and processed grid.

## Regression coverage

The tests cover delayed monitoring causality, internal slope construction, ignored future/lag columns, input immutability, isolated vehicles/segments, identity rejection without state mutation, missing and out-of-range measurements, all five channel freshness checks, source-time/age consistency, cross-segment observations, invalid/duplicate/reversed clocks, gap recovery, three-excursion/two-normal alert episodes and atomic rollback on bad model output or interval overflow. Importing the model functions creates no result directory.

The full root suite passed on local Python 3.12. The only local warning is an external AnyIO pytest-plugin deprecation. The retained release audit also passed its eight frozen-file checks. GitHub CI independently runs the root checks on Python 3.11/3.12 and the Battery checkpoint; archive-dependent verification is local because CI has no access to the original private package downloads.

## Evidence and reproduction

- [thermal_replay.json](thermal_replay.json): final full-run counts, reference comparisons, source hashes and runtime hash.
- [runtime_examples.json](runtime_examples.json): actual monitoring, forecast, unavailable and notification outputs.
- [run_summary.json](run_summary.json): all eleven workflow steps, package hashes and executed code hashes; machine-specific paths replaced with placeholders.
- [Runtime contract](../../docs/THERMAL_RUNTIME.md) and [common runner](../../docs/COMPONENT_RUNNER.md).

```bash
python -m pip install -r requirements-integration.txt
python -m pytest -q
python scripts/run_iteration19_release_audit.py
python scripts/run_component_checks.py \
  --packages-dir /path/to/original-zips \
  --work-dir /path/to/new-healthcar-check \
  --timeout 1800
```

Large raw data, fitted models and full generated JSONL streams remain outside Git. The five original ZIPs are unchanged. The existing aggregate audit still checks the six original saved result streams; the new causal runtime stream has its own comparison stage and hash.

## Evidence limits and next step

This is engineering integration of the existing four-vehicle temperature study. The original 10-second monitoring improvement remains below the 5% gate; original 30/60/120-second forecast comparisons are retained. There are no diagnosed cooling faults, pump/fan channels, validated overheating thresholds, RUL estimates or physical-failure probabilities. Neither `ev_component_acceptance_changed` nor `fully_integrated` becomes true.

Next engineering work: Charging inference, keeping controlled current monitoring/expectation and technical session-termination risk distinct. Battery lab SOH, NC2023 development and independent physical-EV validation remain separate work.
