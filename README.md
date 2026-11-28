# HealthCar-IOT

**EV health monitoring · Predictive maintenance · Contextual Agentic AI**

A semester-project research prototype integrating historical measurements as virtual IoT sensors, MQTT communication, source-specific machine learning and a contextual advisory agent in a unified Streamlit dashboard.

[Semester project materials](semester/README.md) · [System architecture](iot/SYSTEM_ARCHITECTURE.md) · [Quick start](iot/README.md) · [Demo](iot/DEMO_RUNBOOK.md) · [Validation](iot/FULL_ACCEPTANCE_2026-11-28.md)

![IoT smoke tests](https://github.com/sayenooo/HealthCar-IOT/actions/workflows/iot-ci.yml/badge.svg?branch=main)

## 01 — System overview

```mermaid
flowchart LR
    S["8 historical feeds / 5 component domains"] --> M["MQTT / Mosquitto"]
    M --> V["Validation / SQLite measurements"]
    V --> ML["11 source-specific ML tasks"]
    ML --> A["Contextual advisory agent"]
    A --> E["Results / signal lifecycle / evidence"]
    E --> U["Streamlit dashboard"]
    V --> U
    E -. "prior scoped evidence" .-> A
```

[Detailed seven-layer architecture and implementation mapping](iot/SYSTEM_ARCHITECTURE.md).

## 02 — Results

| Metric | Verified outcome |
|---|---:|
| Full historical source gates | 8/8 PASS |
| Input events | 900,033 |
| Model results | 934,836 |
| Reference matches (absolute tolerance 1e-9) | 738,838 |
| Model notification flags | 15,328 |
| Restart parity | 8/8 PASS |
| Representative dashboard browser checks | PASS |
| Fresh Paderborn demo | 30 inputs / 30 matches / 2 notifications / restart parity |

The full historical-data run was performed on Windows at revision `6f15093`. Final software integration into main and CI passed at `f7f71f0`. These are software coverage and reproducibility metrics, not overall prediction accuracy.

## 03 — Component research

| Domain | Monitoring | Predictive task |
|---|---|---|
| [Battery](components/battery/README.md) | BMW pack voltage | NASA laboratory SOH (1/5/10 cycles) |
| [Motor](components/motor/README.md) | Paderborn bearing classification | PRONOSTIA vibration (300 s) |
| [Inverter](components/inverter/README.md) | Laboratory IGBT Vce | Vce indicator (60 s) |
| [Thermal](components/thermal/README.md) | Coolant inlet temperature | Temperature (30/60/120 s) |
| [Charging](components/charging/README.md) | Controlled current response | Current expectation (0.1 s), technical session termination risk (30 min) |

## 04 — Run the project

Windows PowerShell, from the repository root, with the verified environment and original Motor archive:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_demo.ps1
```

View the full dashboard with an existing completed acceptance collection:

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD"
$env:HEALTHCAR_IOT_ACCEPTANCE_DIR = "$PWD\validation-full-v1"
.\.venv-iot\Scripts\python.exe -m streamlit run iot/dashboard.py --server.address 127.0.0.1 --server.port 8502
```

Open http://127.0.0.1:8502. For first setup, source archive requirements and reproduction see [IoT quick start](iot/README.md). The original archives and local databases are not bundled in Git.

## 05 — Repository guide

| Location | Contents |
|---|---|
| [semester/](semester/README.md) | Submission index and defense guide |
| [iot/](iot/README.md) | MQTT, inference, agent, dashboard and IoT tests |
| [components/](components/) | Five original component research modules |
| [docs/](docs/) | Technical documentation and historical research checkpoints |
| [reports/](reports/) | Retained component experiment reports |
| [src/](src/) | Shared result contracts and research code |
| [tests/](tests/) | Original research regression tests |

## Research boundaries

Historical feeds represent separate assets; no live physical vehicle or vehicle control is claimed. The contextual agent is deterministic and advisory only. Technical session termination-code probability is not physical failure probability. Unavailable results never mean healthy. Independent physical vehicle acceptance and the original G5 gates remain open.

[Original research checkpoint (preserved)](docs/ORIGINAL_RESEARCH_CHECKPOINT.md) · [Semester release notes](iot/SEMESTER_RELEASE.md)
