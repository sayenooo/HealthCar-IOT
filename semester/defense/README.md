# HealthCar 3.0 — defense and demonstration

## Current application

Use the **HealthCar 3.0 cockpit** for the project demonstration, not the legacy green interface.

From the repository root (Python 3.10+):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

- Main cockpit: http://127.0.0.1:8513/v3/
- Driver view: http://127.0.0.1:8513/v3/drive/
- Recorded course workflow: http://127.0.0.1:8513/v3/drive/#demo

These URLs are local; the application must be running. See [setup guide](../../iot/HEALTHCAR_V3.md).

## Detailed three-minute demonstration

Use the [final recording script and English narration](DEMO_SCRIPT.md), which supersedes the earlier outline below. The integrated native Windows mode is documented in [DEFENSE_LIVE.md](../../iot/DEFENSE_LIVE.md).

Earlier recording outline (reference):

| Time | Show | Explain |
|---|---|---|
| 0:00–0:20 | Vehicle overview | EV maintenance problem, current application and synthetic telemetry label |
| 0:20–0:40 | Architecture | Historical virtual sensors, MQTT, validated ingestion, inference, agent and UI |
| 0:40–1:10 | Digital twin and component monitoring | Five domains, source selection, measurements and charts |
| 1:10–1:30 | Predictions | Experimental 30-second forecasts and baseline comparison |
| 1:30–1:50 | AI assistant and advisory history | Evidence-based deterministic recommendations and advisory lifecycle |
| 1:50–2:25 | Driver view, course demo | Recorded MQTT delivery, agent decision and simulated human approval workflow |
| 2:25–2:50 | Original research | Historical datasets, held-out metrics and reproduction results |
| 2:50–3:00 | GitHub and conclusion | Reproducibility, scope and future field validation |

Use the actual application screen for the live product demonstration. The course walkthrough shows recorded evidence, not a fresh MQTT transmission. The default application receives synthetic telemetry, not physical vehicle measurements.

## Media publication status

- The selected 57-second Animated Engineering Sketch and its updated presentation were prepared separately; their binaries are not yet stored in this repository.
- A newer three-minute narrated explanatory video was prepared separately using reconstructed visuals. It is not a recording of the running website and is not yet stored in this repository.
- An actual screen-recorded demonstration following the sequence above is recommended for the instructor's additional request.

## Legacy presentation assets (archive/reference)

- [Previous three-slide PowerPoint with Blender preview](HealthCar-IoT-Defense.pptx)
- [Previous standalone Blender preview](cinematic/HealthCar-Cinematic-Preview.mp4)
- [Blender project and rendering instructions](cinematic/README.md)

These assets are retained for reproducibility, not presented as the latest application demo.

## Original three-minute oral defense timing

1. **0:00–0:40** — Explain the driver's problem.
2. **0:40–1:55** — Explain the system architecture.
3. **1:55–3:00** — Introduce the recorded demo, play it, and conclude.

[System architecture](../COURSE_ARCHITECTURE.md) · [Final report](../FINAL_REPORT.md) · [Historical replay](../../iot/FULL_ACCEPTANCE_2026-11-28.md) · [Main project README](../../README.md)
