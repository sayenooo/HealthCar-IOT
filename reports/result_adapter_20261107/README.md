# Task-aware result adapter — 7 November 2026

Base commit: `70c9b0d67f93edb9eb0e24c1e21dbeee999220be`.

The new `healthcar.component_result.v1` Python/JSON interface separates current observations, estimates, timing, unavailable-input status and the meaning of a reported probability. It is an output adapter, not a live sensor/inference service. Original numerical predictions, intervals, identities, source clocks and recommendation text are preserved.

## Verified results

| Check | Result |
|---|---|
| Root pytest suite | 180 passed: 120 existing + 60 adapter tests |
| Task-aware adapter across all six original streams | 776,301 records passed; 11 task types / 5 components |
| Available research estimates | 738,782 |
| Explicit unavailable results | 37,519 |
| Common offline runner | All 8 steps passed, including the new adapter stage |
| Research models/thresholds/acceptance changes | None |

The full-run adapter summary matches the separate run on original archive event streams, including source and deterministic normalized-stream hashes. This verifies output transformation consistency; it does not prove field effectiveness or whole-vehicle integration.

- [adapter_summary.json](adapter_summary.json): per-file hashes, task counts and availability counts.
- [run_summary.json](run_summary.json): the full eight-step verification, archive identities and code hashes; local prefixes are replaced by `<repository>` and `<run_directory>`.
- [examples.json](examples.json): unchanged laboratory SOH, defined charging-session risk, and an explicit unavailable voltage result in the new format.
- [API and reproduction instructions](../../docs/COMPONENT_RESULT_API.md).

## Regression coverage

Tests use fifteen unmodified representative source records, with original file hashes and line numbers recorded in `tests/fixtures/component_events.json`. Invalid-input tests deliberately alter copies; these are software tests, not research measurements.

The checks cover current SOH versus future forecast semantics, absent future observations, per-task component/unit/horizon/asset/clock consistency, nonfinite numbers, boolean flags, invalid intervals, model identity, missing-input responses for every supported task, charging probability definition, history timing, minutes versus seconds, source-record immutability and CLI failure reporting without input modification.

## Boundaries

`available` means an estimate exists and satisfies this result contract. It does not mean healthy, independently validated, or accepted. Physical component-failure probability remains null. Charging risk refers only to the reported technical session-termination code. Unavailable inputs never generate a healthy classification, zero-risk fallback or maintenance alert.

The adapter is stateless: it validates timing within each record, not chronology across a session or freshness relative to real time. It does not translate laboratory observations to real EV diagnoses. Battery's independent validation gates and the other component acceptance requirements remain open.

The next engineering task is to wire existing inference entry points to this output contract, specifying required inputs and per-source history handling. Final live operation and G6 vehicle integration require their own evidence and acceptance.
