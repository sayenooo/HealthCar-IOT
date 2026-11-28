# HealthCar-IOT — setup and reproduction

Implemented historical-data research prototype: virtual sensors → MQTT → validated SQLite measurements → source-specific ML inference → contextual advisory decisions and lifecycle → unified Streamlit dashboard. See [architecture](SYSTEM_ARCHITECTURE.md), [full acceptance](FULL_ACCEPTANCE_2026-11-28.md), [browser acceptance](DASHBOARD_V3.md), and [demo](DEMO_RUNBOOK.md).

## Requirements

Windows PowerShell, Git, Python 3.12, Docker Desktop for MQTT, and the original ZIP archives listed in ../components/research_packages.json. Keep original names and SHA-256 hashes. Dataset and model archives are not redistributed here. Use only authorized source packages. Keep local acceptance databases and logs outside Git.

## First setup / preflight (repository root)

    powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_windows_acceptance.ps1 -Packages "$HOME\Downloads" -Mode Preflight

This creates or uses .venv-iot, installs dependencies and starts the localhost broker. Preflight validates archives, dependencies, broker access and clean tracked checkout. For an existing verified setup, do not reinstall unnecessarily.

## View an existing completed full acceptance collection

    $env:PYTHONPATH = "$PWD\src;$PWD"
    $env:HEALTHCAR_IOT_ACCEPTANCE_DIR = "$PWD\validation-full-v1"
    .\.venv-iot\Scripts\python.exe -m streamlit run iot/dashboard.py --server.address 127.0.0.1 --server.port 8502

Open http://127.0.0.1:8502. The completed report and eight source databases must exist. This mode is read-only and does not require a running broker. If no completed collection exists, use the small demo below; the dashboard cannot fabricate a full collection.

## Fresh small demonstration

    powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_demo.ps1

Requires the Motor ZIP, working venv and Docker engine. Creates a unique directory, runs 30 Paderborn measurement events through actual MQTT and fresh inference, compares reference results and repeats inference to check restart parity. Expected: 30 results, 30 matches, 2 model notifications. See [demo runbook](DEMO_RUNBOOK.md) for opening its separate database.

## Optional full reproduction

Only when a new complete acceptance run is necessary. The original Windows full run took approximately 4 h 55 min; duration depends on the machine. Use a new directory, never overwrite existing evidence.

    $env:PYTHONPATH = "$PWD\src;$PWD"
    docker compose -f iot/compose.yaml up -d
    .\.venv-iot\Scripts\python.exe -m iot.run_acceptance --packages "$HOME\Downloads" --work-dir ("validation-full-"+(Get-Date -Format "yyyyMMdd-HHmmss"))

The runner records acceptance.json, per-source logs and SQLite databases. No full PASS is claimed until all eight source gates and restart parity pass. --prefix is a separate bounded test, not a full acceptance.

## Tests

    $env:PYTHONPATH = "$PWD\src;$PWD"
    .\.venv-iot\Scripts\python.exe -m unittest discover -s iot/tests -v

CI checks fixtures and research integrity. The large full archive-backed run was executed separately on Windows; CI does not reproduce it.

## Scope and safety

Original research baseline: 2f27537411fce572514b5ebccc06102b5d5bff6f. Original model semantics and provenance remain intact. NASA parameters are reconstructed from original fitting data; other paths use pinned model artifacts. Historical saved-result playback remains a distinct mode. No live physical vehicle, hardware sensor installation, automatic maintenance, vehicle control, or calibrated fleet failure probability is claimed. The broker uses anonymous localhost access for the isolated demonstration, not production. Missing evidence does not establish health. Independent physical EV validation and original G5 gates remain open.
