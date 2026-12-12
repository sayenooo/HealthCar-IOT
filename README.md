# HealthCar 3.0

![Project overview — HealthCar IoT](docs/portfolio-cover.svg)
### IoT and Agentic AI-Based EV Health Monitoring and Predictive Maintenance

HealthCar is a research prototype for monitoring electric-vehicle components, predicting selected future signals, and providing evidence-based maintenance advisories through a unified browser interface.

**IoT + AI semester project | Sejong University**

## Live demo

[![Open HealthCar](https://img.shields.io/badge/OPEN%20LIVE%20COCKPIT-0F766E?style=for-the-badge&logo=render&logoColor=white)](https://healthcar-iot-cockpit.onrender.com/v3/)

| Public experience | Explore |
| --- | --- |
| Vehicle cockpit & digital twin | [Open cockpit](https://healthcar-iot-cockpit.onrender.com/v3/) · [Digital twin](https://healthcar-iot-cockpit.onrender.com/v3/#twin) |
| Driver experience | [Driver mode](https://healthcar-iot-cockpit.onrender.com/v3/drive/) |
| Predictive analytics & agent | [Predictions](https://healthcar-iot-cockpit.onrender.com/v3/#predictions) · [AI assistant](https://healthcar-iot-cockpit.onrender.com/v3/#assistant) |
| Historical evidence | [Research library](https://healthcar-iot-cockpit.onrender.com/v3/#research) · [Recorded MQTT walkthrough](https://healthcar-iot-cockpit.onrender.com/v3/drive/#demo) |
| BDAPP trained-model experiments | [ML workspace](https://healthcar-studio.onrender.com/ml) · [Model registry](https://healthcar-studio.onrender.com/models) |

No account or local installation is required for the public demo. The free hosting instance may need to wake up. Public telemetry is synthetic; historical results are separate. Shared settings, live MQTT review and ingestion remain private.

**One HealthCar ecosystem, two academic repositories:**

- **HealthCar-IOT (this repository):** IoT ingestion, agentic advisory workflow, cockpit and MQTT evidence.
- [HealthCar — EV predictive maintenance (BDAPP)](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system): datasets, ten ML studies, baselines, validation and reproducibility.

Public cockpit deployment: [release/public-cockpit](https://github.com/sayenooo/HealthCar-IOT/tree/release/public-cockpit). Local defense and research workflows remain on `main`.

## Engineering overview

**Python · MQTT · Machine learning inference · Agentic workflows · SQLite · Browser interface**

An end-to-end academic IoT research system connecting historical virtual sensors to model outputs, evidence-based advisories and a unified vehicle cockpit. Synthetic cockpit telemetry and archive-backed replay are kept separate; the advisory agent uses deterministic policies and tools, not an LLM.

| Historical replay (28 Nov) | Candidate browser CI (7 Dec) | Research coverage |
| --- | --- | --- |
| 900,033 measurement events | 10/10 checks at revision `614c35d` | 5 EV component domains; 8 historical feeds |

[Architecture](semester/COURSE_ARCHITECTURE.md) · [Final technical report](semester/FINAL_REPORT.md) · [Historical replay evidence](iot/FULL_ACCEPTANCE_2026-11-28.md) · [Cockpit setup](iot/HEALTHCAR_V3.md)

These are scoped verification and coverage counts, not model accuracy or real-vehicle acceptance. The system is a research prototype and does not control physical vehicles.

## 1. Run locally (optional)

**HealthCar 3.0 is the current application.** The integrated historical demonstration is included in this release candidate. The older green interface is retained only as a classic fallback.

Requirements: Python 3.10+ and Git. The standard demonstration uses Python's standard library; Node, Docker, MQTT and research archives are not required for this mode.

Open PowerShell:

```powershell
git clone https://github.com/sayenooo/HealthCar-IOT.git
cd HealthCar-IOT
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

Already cloned? Open the repository, update `main` if appropriate, and run the last command. Preserve any local changes first.

Cross-platform alternative (from the repository root): `python -m iot.v3.launch`.

| Interface | Local URL |
|---|---|
| **HealthCar 3.0 — main cockpit** | **http://127.0.0.1:8513/v3/** |
| Driver view | http://127.0.0.1:8513/v3/drive/ |
| Course demo walkthrough | http://127.0.0.1:8513/v3/drive/#demo |
| Legacy driver interface | http://127.0.0.1:8513/ |
| Legacy service workspace | http://127.0.0.1:8513/service |

These addresses are for optional local execution; the public links above work without installation. Stop the local server with Ctrl+C. See the [full setup guide](iot/HEALTHCAR_V3.md).


### Real historical MQTT demonstration (candidate release)

**Windows one-click defense:** with the existing native Mosquitto service, prepared `.venv-iot` and original Motor ZIP, double-click `Start-HealthCar.cmd` in the repository root (manual approval mode). Run `Start-HealthCar.cmd -CheckOnly` from a terminal for a diagnostic-only preflight. For an explicitly synthetic fallback, double-click `Start-Cockpit.cmd`. See the [14 December defense-day runbook](semester/defense/DEFENSE_DAY_RUNBOOK_20261214.md). The launcher does not install dependencies or start Docker automatically.


On Windows, with a local Mosquitto broker running on port 1883, a prepared `.venv-iot` environment and the authorized original Motor ZIP in Downloads:

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD"
.\.venv-iot\Scripts\python.exe -m iot.defense_live
```

Docker is optional. Install the research dependencies with `python -m pip install -r iot/requirements.txt -r requirements-integration.txt` using the prepared environment. The Docker-specific wrapper remains available as an alternative.

Open http://127.0.0.1:8514/v3/#research and expand **Paderborn**. This launcher runs the existing bounded historical course acceptance and shows actual model outputs, agent evidence, receiver-stage receipt counts and final verification flags in HealthCar 3.0. It does not route laboratory data into the synthetic vehicle overview. The operator approval is an automated test fixture in this mode. To run human review in the cockpit instead, add `--manual` to the Python command and open http://127.0.0.1:8514/v3/review/ after the manual receiver is ready. Use the private review token printed in the terminal.

The original bounded course runner passed separately on 30 November. On 7 December, the student reported a fresh integrated manual run with all eight evidence checks matched, using native Windows Mosquitto instead of Docker. See [local acceptance evidence](iot/DEFENSE_ACCEPTANCE_2026-12-07.md). Nine student screenshots document the synthetic cockpit; no additional run-specific screenshot is included. The official classroom broker contract remains unverified. See [defense live guide](iot/DEFENSE_LIVE.md).

## 2. Current product

The cockpit presents a vehicle cutaway with interactive component hotspots and a consistent interface for all five EV domains.

| Feature | Purpose |
|---|---|
| Vehicle overview & digital twin | Vehicle status, component hotspots and open advisories |
| Battery, motor, inverter, thermal, charging | Source-specific signals, history, charts and CSV export |
| Predictions | Experimental 30-second predictions and persistence comparison |
| AI assistant | Deterministic, evidence-based answers and recommendations |
| Advisory history | Open/resolved advisory episodes and supporting details |
| Original research | Published held-out results across eight independent historical feeds |
| Data sources & vehicle settings | Source selection, freshness, connection and configurable rules |

**Demo data:** Road drive and DC fast charge are independent synthetic scenarios. The Original research page shows separate historical research evidence. The recorded course walkthrough illustrates a previous MQTT run; it does not publish messages itself.

## 3. System architecture

```mermaid
flowchart LR
  S["Historical datasets / virtual sensors"] --> M["MQTT broker"]
  M --> V["Validated ingestion"]
  V --> P["Source-specific ML inference"]
  P --> A["Contextual advisory agent"]
  A --> D["SQLite / evidence"]
  D --> U["HealthCar cockpit / research views"]
  A --> R["Course MQTT action workflow"]
  R --> H["Human approval for high-risk simulated tickets"]
```

The diagram summarizes the research and course workflow; the default cockpit simulation uses its own telemetry ingress, not the full historical MQTT replay. The agent uses deterministic tools and policies, not an LLM. No physical vehicle actuation is supported.

[Detailed course architecture](semester/COURSE_ARCHITECTURE.md) · [IoT implementation](iot/README.md) · [Component research](components/README.md)

## 4. Results and validation

Recorded full historical replay (28 November 2026):

| Metric | Recorded result |
|---|---:|
| Historical measurement events | 900,033 |
| Model outputs | 934,836 |
| Reference matches (absolute tolerance 1e-9) | 738,838 |
| Model notification flags | 15,328 |
| Source gates and restart parity | 8/8 |

These are reproduction and coverage counts, not model accuracy. The historical feeds represent independent assets and do not constitute a single real EV.

Selected held-out findings include NASA battery +1-cycle MAE of 0.469 percentage points versus 0.566 for persistence, thermal +120 s MAE of 0.602 °C versus 0.914 °C, and charging session-risk ROC-AUC of 0.804. Some models underperform their baselines; see the full evaluation for limitations.

[Historical acceptance report](iot/FULL_ACCEPTANCE_2026-11-28.md) · [Held-out evaluation](iot/COURSE_EVALUATION.md) · [Cockpit test report](iot/HEALTHCAR_V3_TEST_REPORT.md)

### Verified candidate CI — 7 December 2026

All three workflows passed at [candidate revision 614c35d](https://github.com/sayenooo/HealthCar-IOT/commit/614c35d60cf4dd1b295e795bc517308b4e6ebc83):

- [IoT smoke tests](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47787769253).
- [Research integrity checks](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47787769022).
- [Chromium browser acceptance: 10/10](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47787769006), including manual review, authentication, persistence and screenshot capture.

Five real cockpit screenshots are available in the browser run's `healthcar-cockpit-screenshots` artifact (subject to GitHub artifact retention). They show the synthetic cockpit and research library, not an archive-backed live run. Browser acceptance uses isolated fixtures. The subsequent student-reported archive-backed manual Windows run matched all eight recorded-evidence checks; see the local acceptance evidence above.

## 5. Course submission and demonstration

| Material | Link |
|---|---|
| Course submission index | [semester/README.md](semester/README.md) |
| Technical final report | [Final report](semester/FINAL_REPORT.md) |
| Architecture | [Course architecture](semester/COURSE_ARCHITECTURE.md) |
| Website setup | [HealthCar 3.0 guide](iot/HEALTHCAR_V3.md) |
| Defense and demo materials | [Defense guide](semester/defense/README.md) |
| Recorded MQTT course run | [Course acceptance](iot/COURSE_ACCEPTANCE_2026-11-30.md) |
| Approval workflow evidence | [7 December local acceptance](iot/DEFENSE_ACCEPTANCE_2026-12-07.md) |
| Three-minute narration | [Recording script](semester/defense/DEMO_SCRIPT.md) |

For a live demonstration, open the current cockpit first. The repository PowerPoint and Blender preview are older presentation assets. The final sketch and newer detailed three-minute video are not yet published in this repository; see the defense guide for status.

## 6. Repository navigation

| Path | Contents |
|---|---|
| `iot/v3/` | Current HealthCar 3.0 cockpit and launcher |
| `iot/` | IoT integration, agent, research runtime and tests |
| `components/` | Five-component model research and evidence |
| `semester/` | Course report, architecture and defense materials |

## 7. Scope and limitations

HealthCar is an academic research prototype, not a certified diagnostic system or a physical vehicle controller. Synthetic telemetry, historical replay and recorded demonstrations are not prospective live-EV validation. Classroom broker compatibility remains unverified. See the final report for the complete evaluation and safety limitations.

