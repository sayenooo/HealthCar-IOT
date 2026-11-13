# G6 canonical source-code provenance coverage — 2026-11-13

## Root cause

The original twelve-step `scripts/run_component_checks.py` reports
`code_sha256` for primary verifier scripts, component runtime files and
source bindings. **It omitted a set of canonical launchers and the
original source-specific Parquet readers**, notably
`scripts/read_pinned_thermal_grid.py`. That decoder recently received
the critical original `ambient_source_time` repair.

Therefore, an unchanged source/model archive and even identical output
stream bytes could previously produce a nominally comparable `code_sha256`
provenance report without attesting that decoder's source bytes, the G5
orchestrator or the locked dependency requirements. This is a
**reproducibility evidence gap**, not proof of a prediction regression.

## Implemented guardrail

Added `CANONICAL_G5_PROVENANCE_FILES` (11 exact paths) and
`canonical_g5_code_hashes(root=ROOT)` to the original runner. After
successful component execution, its existing full model/runtime-code
hash inventory is now extended with:

- `scripts/read_pinned_thermal_grid.py`
- `scripts/read_pinned_charging_grid.py`
- `scripts/run_g5_offline_scenario.py`
- `scripts/report_verified_runtime_outputs.py`
- `scripts/preflight_g5_environment.py`
- `scripts/run_g5_canonical.py`
- `scripts/run_g5_two_replays.py`
- `scripts/compare_g5_runs.py`
- `scripts/run_g5_g6_windows.ps1`
- `requirements.txt` and `requirements-integration.txt`

Each must exist as a regular file, **not a symbolic link**; missing/unsafe
files fail closed instead of being omitted from the original run's
persisted code identity. All 11 paths were independently checked against
the connected current GitHub `main` tree: **11/11 exist**.

The existing read-only independent G6 comparison already enforces exact
equality of full `code_sha256` maps; it now has the actual G5 reader and
orchestrator bytes available to compare, so a changed decoder between
two complete runs makes their provenance **incomparable**.

## Engineering tests

Added four adversarial tests for complete coverage of canonical paths,
source byte mutation sensitivity, missing/symlinked source rejection,
and G6 `incomparable` on altered reader hash with otherwise unchanged
streams.

In an isolated source-only mirror of the prior checked-out HealthCar
snapshot, with explicitly marked placeholders for two missing *snapshot*
source files (which are both confirmed present in current GitHub main),
**60/60 local tests PASS** on Python 3.13.5. This is a **source-only
engineering test**, not the fresh entire current GitHub head test suite,
not a Python 3.12 run, and not a full original-source model replay.

## Limits

GitHub Actions remains blocked **before runner allocation**; see
[Issue #18](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/18).
The local host has Python 3.13.5 instead of 3.12 and lacks required
`pyarrow==26.0.0` and `xlrd==2.0.1`, so it cannot produce a canonical
five-original-ZIP 12/12 G5 PASS or two complete G6 runs.

This change is an identity/attestation improvement only; it neither
refits models nor replaces independent labelled physical EV fault data.
