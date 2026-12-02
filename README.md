# HealthCar-IOT

**EV health monitoring · Predictive maintenance · Contextual Agentic AI**

HealthCar is a semester research project and a local browser-based software MVP. It integrates five component domains (Battery, Motor, Inverter, Thermal, Charging), historical source-specific ML, a deterministic contextual advisory agent and read-only external telemetry ingestion. Physical vehicle connectivity and fault detection are not validated.

## Start here

| Track | Purpose | Entry point |
|---|---|---|
| HealthCar 3.0 | New vehicle cockpit, synthetic scenarios and gateway mode | [Windows launch and demo guide](iot/HEALTHCAR_V3.md) · [Audit](iot/HEALTHCAR_V3_AUDIT.md) · [Test report](iot/HEALTHCAR_V3_TEST_REPORT.md) |
| HealthCar Product (classic) | Driver overview, monitoring, experimental prediction, alerts and settings | [Product guide](iot/PRODUCT.md) · [Product acceptance](iot/PRODUCT_ACCEPTANCE_2026-12-02.md) |
| IoT + AI course | MQTT virtual sensor loop, agent tools, receiver ACK and human approval of simulated actions | [Submission hub](semester/README.md) · [Course acceptance](iot/COURSE_ACCEPTANCE_2026-11-30.md) |
| Original research | Eight independent historical feeds, pinned models and reproducibility | [Original architecture](iot/SYSTEM_ARCHITECTURE.md) · [Held-out metrics](iot/COURSE_EVALUATION.md) |

### Run the HealthCar 3.0 cockpit (Windows)

From the `feat/healthcar-v3` checkout with Python 3.10 or newer:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

Open [http://127.0.0.1:8513/v3/](http://127.0.0.1:8513/v3/). The [demo guide](iot/HEALTHCAR_V3.md) covers switching to gateway-only mode, connecting an exporter, and viewing bounded original-model runs.

### Run the classic product (Windows)

From the product checkout with the existing Python environment (override with `-Python` if needed):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_product_bench.ps1 -VerifySettings -VerifyGateway -VerifyAdaptive
```

Open http://127.0.0.1:8513/. This is a synthetic simulation; the launcher creates a fresh temporary database. Add `-OriginalAll` only with the verified original source archives available. The separate Original ML panel computes bounded historical research results.

Stop the bench with Ctrl+C before starting the persistent gateway-only website:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_product_live.ps1
```

No synthetic telemetry is generated in gateway-only mode. See [vehicle preflight and exporter requirements](iot/VEHICLE_PREFLIGHT.md). Do not publish local credentials, archives or databases.

### Product architecture

```mermaid
flowchart LR
    S["Synthetic bench OR authorized external exporter"] --> G["JSONL adapter / local HTTP telemetry API"]
    G --> V["Schema, identity, units, sequence, timestamp"]
    V --> D[("SQLite telemetry")]
    D --> P["Configured policy / temperature trend"]
    D --> M["Adaptive regression: shadow mode"]
    P --> A["Contextual advisory agent"]
    M -. "evidence only" .-> A
    P --> N[("Advisory episodes")]
    A --> U["Driver overview / service workspace"]
    N --> U
    D --> U
    R["Separate historical inference"] --> U
```

**Product evidence:** 47 cumulative automated tests passed across three recorded Windows runs, five synthetic regression channels passed the API scenario, and the gateway-only empty state was observed in the browser. See the [scoped acceptance report](iot/PRODUCT_ACCEPTANCE_2026-12-02.md). These are not physical validation or a fresh combined release-head CI run.

## Original research track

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
