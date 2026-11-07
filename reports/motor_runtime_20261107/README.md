# Motor feature-to-result integration — 7 November 2026

Base commit: `6c242f4a978665ec4f8b479c204d654ddb9b4a06`.

The frozen Motor classifiers and vibration forecasters now return `healthcar.component_result.v1` directly through two source-bound runtimes. The input boundary is the original published completed-record feature tables, not raw waveforms or live EV telemetry. No training, calibration or research acceptance changes were made.

## Verified results

| Check | Result |
|---|---|
| Paderborn input | 952 records from 12 laboratory bearings |
| PRONOSTIA input | 7,532 records from 6 laboratory bearings |
| Newly computed responses | 8,484 |
| Available results matching archived references | All 8,449; exact metadata/flags/text, absolute numeric tolerance 1e-9 |
| Explicit unavailable responses | 35 warmup/history-recovery records; historically omitted from the event stream |
| Notifications | 80, unchanged |
| Existing Motor scientific checks | 72 passed |
| Root tests | 277 passed: 222 existing + 55 Motor boundary cases |
| Common offline runner | All 9 steps passed |

- [motor_replay.json](motor_replay.json): counts, pinned input/artifact hashes and deterministic runtime JSONL hash.
- [runtime_examples.json](runtime_examples.json): actual classification, notification, warmup and forecast results.
- [run_summary.json](run_summary.json): full common-run evidence, package/code hashes and commands; local prefixes replaced by `<repository>` and `<run_directory>`.
- [Input contract and reproduction](../../docs/MOTOR_RUNTIME.md).

The standalone Motor replay and the common-run Motor stage produced identical counts and JSONL SHA-256. All used source tables, reference events and nine frozen artifacts were checked against the repository-pinned manifest before deserialization. The runtime verifier leaves its source package unchanged. The existing scientific verifiers run in isolated copies.

## Behavior retained and hardened

Paderborn uses the original fusion feature schema, classification thresholds, two-of-three evidence rule and 60-second cooldown, with separate state for each bearing/regime. Distinct source records with the same second-resolution timestamp remain scoreable, resetting the alert episode as in the original code. Replayed source records and reversed clocks abstain.

PRONOSTIA computes causal features from its own six-record history at the original 10-second spacing, then predicts RMS 300 seconds ahead using the frozen model and empirical interval. Supplied lag columns, future labels and predictions cannot override history. Missing inputs, nonpositive RMS, bad clocks and gaps produce explicit unavailable responses. Unexpected model faults, nonfinite output and interval overflow raise an error without committing stream state.

Tests cover both task paths, input types and missing channels, source/bearing isolation, timing ties/repeats/reversal, alert cooldown, two-of-three flags, warmup/recovery, bounded causal history, ignored future fields, invalid calibration and model-failure rollback.

## Remaining gates

This completes the Motor laboratory inference boundary only. The original negative forecast comparison remains unchanged. These 18 laboratory bearings do not establish EV traction-motor validation, RUL, physical-failure probabilities or final vehicle integration. Battery independent-EV validation also remains open. The next engineering task is the Inverter inference boundary.
