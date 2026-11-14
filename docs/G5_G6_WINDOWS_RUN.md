# G5/G6 Windows original-source run

The private datasets remain **on your own PC**. This helper never pushes
source ZIPs, model binaries, original telemetry, or outputs to GitHub.

Requirements: Windows, an existing pinned **Python 3.12** HealthCar virtual environment (or official Python 3.12 with `py.exe` to create one),
Internet access for **one-time pinned wheel installation**, five original
research ZIPs already downloaded into a local directory, and sufficient
RAM/disk space for two isolated extractions/replays. Long original-source
runtime and a per-stage timeout of 1800 seconds still apply.

From a PowerShell terminal in the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_g5_g6_windows.ps1 `
  -PackagesDir "C:\HealthCar\original_zips" `
  -OutputRoot "C:\HealthCar\g5_two_runs_001"
```

## Before the long original-model run

You can check the **actual five original ZIP SHA-256 digests**, Python 3.12
interpreter and exact pinned scientific packages **without running any frozen
models or tests**:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_g5_g6_windows.ps1 `
  -PackagesDir "C:\HealthCar\original_zips" `
  -OutputRoot "C:\HealthCar\g5_two_runs_001" -PreflightOnly
```

After this check succeeds, run the same command **without** `-PreflightOnly`.
The full launcher now runs the complete root `python -m pytest -q` suite
first. Any test failure **blocks** the expensive original five-source runs.
This provides a local source-only test gate while GitHub-hosted runners remain
unavailable; it does **not** make GitHub CI green.

You must use the **exact real five original ZIPs** under `PackagesDir`; the
repository does not contain the private ZIPs. Do not unpack or rename their
contents, disable package SHA verification, relax required package versions,
publish source/model bytes, or label an incomplete run PASS.

The script creates a separate Python 3.12 environment under LOCALAPPDATA;
it does **not** upgrade your existing system Python. It installs the **exact**
`requirements-integration.txt` packages, runs the content-hash and environment
preflight before allocating outputs, then invokes
`scripts/run_g5_two_replays.py` for two original 5-component verification
runs with comparison of five source-separated result streams and provenance.

**Failure is not success.** A non-zero exit means missing Python, pip/network
failure, incorrect package SHA, original model timeout, failed source/inventory
verification or a mismatch between the two runs. Inspect only the local logs.
Never select a new model, relax the SHA checks, edit original research packages,
or declare real EV fault validation based on successful offline replay.

This is a convenience Windows launcher. The source-only code, unit tests and
offline run in this branch have been executed on Linux; this PowerShell wrapper
has **not** yet been executed on a Windows PC, so it is not Windows E2E-tested.

## Diagnose a previous incomplete run without changing it

On **Draft PR #30** (branch `test/g5-windows-combined-fixes`), use the read-only diagnostic below for a local run such as `_007`. The referenced output root must already exist; do not rerun models into it.

```powershell
& "$env:LOCALAPPDATA\HealthCar-g5-pinned-python312\Scripts\python.exe" .\scripts\diagnose_g5_windows.py --output-root "$env:USERPROFILE\Documents\HealthCar_g5_two_runs_007"
```

This prints the status/stage/error/exit code of each existing replay, step-level progress and the **relative filename** of the first failing verifier log. It also distinguishes a successful 12-step chain from a **failed stream-integrity attestation**, so a false PASS is not inferred. You can open that named file locally under `original_run_1/component_run/logs/` to inspect the error. The diagnostic does **not** certify G5/G6 acceptance or perform any write.

If your exact five original ZIPs are available in a private directory, add:

```powershell
--packages-dir "C:\path\to\your\original_five_zips"
```

when invoking the command (on the same line), to classify Thermal and Charging reference differences as **byte-identical**, **CRLF-only**, or **content-different**. This check validates each original ZIP against its SHA-256 registry before reading the archived reference. It never normalizes or rewrites model outputs.

After diagnosing, use a *new* output directory for an actual G5/G6 run. Never interpret an old incomplete `_007` as an accepted 12/12 replay.


## One-command recovery from the historical `_007` failure (PR #30)

The PR also includes `scripts/recover_g5_g6_windows.ps1`: a **safe wrapper**
for users who already have the five original ZIPs in
`%USERPROFILE%\Documents\HealthCar_original_zips` and the pinned
`%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe`.

From a PowerShell terminal after checking out the combined-fixes branch:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\recover_g5_g6_windows.ps1
```

The launcher diagnoses the old `_007` **read-only** (when present) against
the SHA-verified immutable originals, checks all 764,205 archived Thermal/Charging
JSONL references using the stdlib-only `--full-jsonl` audit, chooses the
next unused `HealthCar_g5_two_runs_008` through `_099` output directory,
then delegates to the existing strict Windows G5/G6 runner. That runner
checks canonical Python 3.12, installs exact pinned requirements, runs
repository-wide pytest, then performs **two fresh full original-source replays**.

If the fresh run fails, the wrapper attempts to print a read-only diagnosis
of the new failed output before re-throwing the error. It never writes into
old output roots or source ZIPs. It accepts only
`status=matched`, `runs_completed=2`, `do_not_consume=false` and
`scoped_g6_reproducibility=true` in `two_run_summary.json`.
That is scoped engineering reproducibility, **not** independent field EV
failure-validation acceptance.

To **diagnose only** without executing any original model:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\recover_g5_g6_windows.ps1 -DiagnoseOnly
```

Override the source directory using `-PackagesDir "C:\path\to\five\original_zips"`
if your archives live elsewhere. Unlike the archived source integrity
check and its Python unit tests, this PowerShell wrapper is **not yet
Windows E2E-tested**. Local source-only tests for its guard ordering,
fail-closed acceptance, no-overwrite behavior, and failed-run diagnosis:
**6 passed** on the audit host; original archive audit tests: **8 passed**.
