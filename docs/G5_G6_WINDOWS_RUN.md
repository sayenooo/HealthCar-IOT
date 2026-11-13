# G5/G6 Windows original-source run

The private datasets remain **on your own PC**. This helper never pushes
source ZIPs, model binaries, original telemetry, or outputs to GitHub.

Requirements: Windows, the official **Python 3.12** with `py.exe`,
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
