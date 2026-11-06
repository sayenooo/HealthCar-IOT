# Component interface and replay check — 6 November 2026

**Engineering checks passed within the scope below. Full HealthCar G6 integration remains open.**

Audited GitHub base: `5f73101b57c191facee0c85f4b5c83482e685753`.
This change fixes invalid Battery streaming inputs and adds repeatable checks of saved component outputs. It does not change fitted models, thresholds, research acceptance decisions, or dataset roles.

## Results

| Check executed in this review | Result | Scope |
|---|---|---|
| Root pytest suite | 111 passed: 91 existing + 20 new | Research gates, Battery input regressions and interface-validator regressions |
| Root iteration 19 release audit | Exit 0 | Historical release audit only |
| Battery frozen-model replay | 55,843 source rows; 555 completed windows across 8 BMW trips; 6 notifications unchanged | Input Git blob hashes checked; status, estimates, residuals, thresholds, flags and recommendations matched saved replay |
| Motor independent verifier | 17 checks passed; 55 preserved core checks inspected (72 reported total) | Six published derived artifacts checked against their SHA-256 manifest; no retraining |
| Inverter execution verifier | 109 checks passed | Independent metrics, sequential replay, missing/stale inputs and future-perturbation checks; preparation verifier not rerun |
| Thermal verifier/export | 125 checks passed | Saved predictions, source hashes, split roles and common export; no retraining |
| Charging monitoring verifier/export | 43 checks passed | Metrics, calibration, episode reconstruction and export |
| Charging session-risk verifier/export | 36 checks passed | Historical features, frozen-model replay, missing inputs and delayed-history sensitivity |
| Common saved-output audit | 776,301 records across six streams / five components | Required fields, finite numbers, identity strings, boolean flags, unavailable-estimate handling, probability definition and owner explanation presence |

See [interface_audit.json](interface_audit.json), [battery_replay.json](battery_replay.json), and [verification_summary.json](verification_summary.json). The last file records package identities, archive hashes, environment versions and verifier summaries. Motor's full PRONOSTIA derived table was recovered from its original package and matched against the repository's published decompressed SHA-256; its gzip was reconstructed locally because the connector could not deliver the binary blob. No raw source data or large model/event files were added to GitHub.

## Fixed Battery input failure

Previously `StreamMonitor.step` immediately converted a required timestamp: a missing or malformed value raised an exception; NaN could enter `last_time`, weakening subsequent time-order checks. A malformed numeric channel also raised during conversion.

Missing, nonfinite, boolean or non-convertible timestamps now return `insufficient_data`, clear prediction history and alert streak, and preserve the last valid timestamp. Malformed numeric channels also abstain. The next valid observation starts warmup. Duplicate/reversed valid clocks retain the existing explicit rejection. Nine regression cases exercise these transitions; the real eight-trip replay is unchanged.

## Reproduce

Run from the repository root with the documented dependencies:

```bash
python -m pytest -q
python scripts/run_iteration19_release_audit.py
python scripts/verify_battery_saved_replay.py --package-root /path/to/HealthCar_Battery --output /tmp/battery_replay.json
```

The last command needs the trusted original completed Battery package listed in `verification_summary.json`, including its source files and frozen model objects. It does not retrain or modify the package.

From each extracted component package, run the existing verifier:

```text
Motor:    python scripts/verify_motor_execution.py
Inverter: python scripts/verify_inverter_execution.py
Thermal:  python scripts/verify_and_export.py
Charging: python scripts/verify_monitoring.py
Charging: python scripts/verify_session_risk.py
```

For Motor in the repository, first run `python scripts/restore_published_results.py` from `components/motor`. Use isolated scratch copies of the supplied packages: their existing verifiers regenerate report/export files. Thermal and Charging require pyarrow; the tested versions are recorded in the summary.

Then pass the six separate streams explicitly:

```bash
python scripts/audit_component_outputs.py \
  --input /path/to/HealthCar_Battery/results/healthcar_battery_events.jsonl \
  --input /path/to/HealthCar_Motor/results/models/motor_events.jsonl \
  --input /path/to/HealthCar_Inverter/results/models/inverter_events.jsonl \
  --input /path/to/HealthCar_Thermal/results/healthcar_common_results.jsonl \
  --input /path/to/HealthCar_Charging/results/monitoring/healthcar_charging_results.jsonl \
  --input /path/to/HealthCar_Charging/results/session_risk/healthcar_session_risk_results.jsonl \
  --output /tmp/interface_audit.json
```

Missing components produce exit code 2; malformed records fail with a filename and line number. Extra component-specific fields are retained and inventoried. This is a selected-invariant interface check, not a complete semantic schema or chronological replay validator.

## Boundaries and next engineering step

- The three Inverter/Thermal/Charging implementations still live in separate packages. This audit makes their current outputs reviewable; it does not import them or create one application entry point.
- Sources remain separate: BMW trips, NASA/CALCE cells, bench bearings, IGBT devices, CUPRA Born trips, controlled charging recordings and charging-post sessions. Their clocks and physical identities must not be combined into a fictitious vehicle history.
- Battery's laboratory `observed` value is the current measured SOH at forecast origin; future-observation null checks cannot be applied blindly to every task. A common live interface needs explicit current-versus-target observation semantics.
- Charging's non-null `fault_probability` refers to a reported technical session-termination code. Its `probability_definition` must travel with the estimate; it is not a physical component-failure probability. Historical end-code availability remains assumed; delayed-history sensitivity is retained.
- Recommendation checks establish that explanations exist, not that recommendations have been prospectively validated with vehicle owners.
- Battery NC2023 and external-data acceptance are unchanged; this review does not create independent validation data or close the previously failed recall gates.

Next: import the three remaining implementations in provenance-preserving changes, define task-specific observation semantics and unavailable-input responses, and add a common launcher that keeps each source separate. Final vehicle integration still requires accepted components and suitable linked vehicle evidence, as specified in [next research gates](../../plans/NEXT_RESEARCH_GATES.md).
