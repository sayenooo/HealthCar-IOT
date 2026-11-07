# Battery measurement-to-result integration — 7 November 2026

Base commit: `7c734a7968c8d0b3ff11845f23d88c68d74c199c`.

The existing frozen BMW pack-voltage monitor now returns `healthcar.component_result.v1` directly from completed-window measurements through `BMWVoltageRuntime`. This implements the Battery A research inference boundary; Battery laboratory SOH and NC2023 validation are unchanged.

## Evidence

| Check | Result |
|---|---|
| Original raw source input | 55,843 rows, Git blob identities verified |
| Completed windows | 555 across 8 source trips |
| Runtime estimates | 547 available; 8 initial warmup responses |
| Notification count | 6, unchanged |
| Runtime/reference comparison | All 555 normalized results match: exact metadata/text/flags; absolute numeric tolerance 1e-9 |
| Root tests | 222 passed: 180 existing + 42 runtime regression cases |
| Common offline runner | All 8 steps passed |

- [battery_replay.json](battery_replay.json): replay counts, comparison status and computed JSONL SHA-256.
- [runtime_examples.json](runtime_examples.json): actual warmup, available and notification results from the source replay.
- [run_summary.json](run_summary.json): complete runner evidence and code/package hashes; local prefixes replaced by `<repository>` and `<run_directory>`.
- [Runtime instructions and input schema](../../docs/BATTERY_RUNTIME.md).

The verification recomputes windows from raw source measurements and executes each trip's frozen model. Preserved events are used only for comparison, never as inference input. No training, recalibration or retuning was performed. The new runtime-output file is generated from inference and included in the common runner output.

Regression tests cover the measurement-to-notification chain, interleaved independent trip instances, wrong/missing source identifiers, numeric types and booleans, invalid/missing clocks, duplicate/reversed clocks, gaps, each missing channel, retained input bounds, cooldown across invalid input, invalid calibration, malformed model output and state rollback. Caller-supplied lag/prediction/future-label columns cannot override internal observed history.

During integration the verifier's source-loading path was found to regenerate derived tables. `load_bmw(write_outputs=False)` now avoids those writes during verification; normal experiment runs retain the default behavior. No source tables or frozen model parameters were changed.

## Boundaries

The source asset has no verified physical-vehicle identifier; its eight trips are not eight independent EVs. This runtime accepts only the pinned BMW research trips and completed 10-second means with the documented channels. It is not a generic live-car model, an OBD receiver, an SOH/RUL service or an independently validated fault detector.

Missing data yields unavailable predictions, never a healthy or zero-risk fallback. Source mismatch does not mutate another trip's state. Unexpected model faults raise an explicit error and roll back the stream state. The result still carries research-only evidence and no physical-failure probability.

Battery EV validation and final whole-vehicle integration remain open. The next engineering task is the next component's inference boundary with its own source-specific input and history rules.
