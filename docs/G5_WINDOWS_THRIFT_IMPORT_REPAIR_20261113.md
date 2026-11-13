# Windows G5 root pytest collection: missing Apache Thrift — 2026-11-13

## Observed in actual Windows Python 3.12 log

The real user's fresh five-archive preflight passed with exact canonical
Python 3.12, the seven previously pinned packages and 5/5 original ZIP hashes.
**No source models had run.** The full-mode launcher then ran root `pytest -q`
and stopped during collection with four import errors:

- `tests/test_g5_charging_current_new_input.py`
- `tests/test_read_pinned_thermal_grid.py`
- `tests/test_thermal_full_original_numeric_replay.py`
- `tests/test_thermal_pinned_float_source_clock.py`

Each error traced to top-level `from thrift.Thrift import TType` in
`scripts/read_pinned_thermal_grid.py` or
`scripts/read_pinned_charging_grid.py`, yielding
`ModuleNotFoundError: No module named 'thrift'`. This is a **packaging
omission**, not failed model inference or failed original data checks.

## Fix

- Declare `thrift>=0.25,<0.26` in root `requirements.txt`, so local and
  hosted source-only test collection can import both original readers.
- Pin `thrift==0.25.0` in `requirements-integration.txt`, aligning the
  Windows source-only test gate and the exact Python 3.12 environment.
- Require this version in `preflight_g5_environment.REQUIRED`. A missing
  or different version **fails closed before any model execution**.
- Include `thrift` in both original 12-step runner dependency provenance and
  independent two-run G6 environment comparison.
- Add tests that declare the pinned dependency, verify its import API, and
  simulate a missing distribution to prove `preflight.evaluate` returns
  `blocked` before models start.

The official Apache Thrift release has a published Python 3.12 Windows x64
wheel: https://pypi.org/project/thrift/0.25.0/ . The source-specific Linux
fallback also requires `libsnappy.so.1`, but that native library is **not
required to import the helper** or to run Windows' canonical PyArrow-based
original source path; do not attempt to install `libsnappy.so.1` on Windows.

## Validated scope and next step

A small source-only Linux copy with this exact dependency/provenance patch
passed **56/56** available tests. This was not a current complete-main CI
suite, did not execute Windows with `thrift==0.25.0`, and is **not** a full
original-ZIP G5/G6 PASS. The patch is narrowly scoped to dependencies and
test collection and does not alter archived data/models.

On the user's existing Windows command prompt, **after this is merged to
`main`**:

```cmd
cd /d "%USERPROFILE%\Documents\HealthCar_G5_repo"
git pull origin main
powershell -ExecutionPolicy Bypass -File ".\scripts\run_g5_g6_windows.ps1" -PackagesDir "%USERPROFILE%\Documents\HealthCar_original_zips" -OutputRoot "%USERPROFILE%\Documents\HealthCar_g5_two_runs_001"
```

The script auto-installs pinned wheels and reruns preflight and root pytest;
do **not** bypass the test gate. It creates a fresh output directory only
once it begins the two actual source-model runs. If a partial directory
already exists, use a new `-OutputRoot`.
