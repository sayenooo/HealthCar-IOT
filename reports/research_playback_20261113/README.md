# Saved-result playback checkpoint — 13 November 2026

The new scenario CLI passed on 15 unmodified source examples covering all five components and eleven task types: 11 available results and four unavailable results. See [report](report.md), [deterministic summary](summary.json), [usage and limitations](../../docs/RESEARCH_REPLAY.md).

Validation: **75 tests passed** on Python 3.12 (60 existing result-contract tests plus 15 new playback tests). New checks cover deterministic repeated runs, all-component coverage, explicit unavailable results, no output overwrite, missing/malformed input, source-hash and identity mismatch, duplicate/out-of-order events, unknown clocks, incorrect task declarations, unsafe paths and CLI exit codes. No full 500-test rerun is claimed for this documentation/code increment; CI runs the repository suite.

Example provenance is retained in `examples/research_replay/provenance.json`. This is sparse saved-result playback, not new model inference or a full sequential system experiment. No positive-notification example is included. G5 runtime orchestration and G6 complete robustness/performance demonstration remain open. Scientific acceptance and thresholds are unchanged.
