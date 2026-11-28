# M07.4 — Windows execution and model evidence

## Local original Motor model check (2026-11-28)

The original Motor ZIP SHA-256 matched the repository pin d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472. Original archived train_motor_models.py inference functions and frozen joblib objects were executed locally, without fitting. Paderborn: all 952 held-out classifications, original review flags, model names and 80 notifications matched. PRONOSTIA: causal six-record prefixes computed from the original source; frozen models evaluated in batches per bearing, 7497 forecasts and interval bounds matched the original JSONL within absolute 1e-9 (maximum observed difference 8.881784197001252e-16), 35 prefixes were not scoreable. The first single-record PRONOSTIA attempt exceeded the local execution limit; the batch check is not evidence of the IoT runtime single-step or broker behavior. No new independent scientific validation is asserted.

## Windows runner

Use the exact five registered ZIPs (not extracted folders), all together in one directory. Run from a clean checkout of the IoT branch. Python 3.12 and a running Docker Desktop engine are required. PowerShell:

    powershell -NoProfile -ExecutionPolicy Bypass -File iot/run_windows_acceptance.ps1 -Packages "$HOME\Downloads" -Mode Prefix

The script creates an isolated .venv-iot, installs pinned dependencies, starts the local broker and runs the prefix gate. It does not change the checked-out branch or stop other Docker containers. The default mode is Prefix; Full is explicit. Each attempt uses a fresh validation directory unless a new WorkDir is provided. The script does not change the global PowerShell execution policy.

Subprocess stdout/stderr logs are retained even if a publisher or inference worker fails. The prefix verifier retains only matching reference records rather than building the full normalized reference dictionary. The archive bytes and raw source table may still be large. If the prefix gate fails, inspect acceptance.json and the failed source's logs. Prefix success does not establish full acceptance. This script was authored, not run on Windows in the assistant container, which lacks the broker/dependencies and direct GitHub checkout access.
