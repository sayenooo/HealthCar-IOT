# HealthCar IoT

EV health monitoring and predictive maintenance — historical sensor feeds, MQTT, machine-learning detection, agentic advisories, and a driver-facing interface.

## Presentation & demo

- [Defense materials and playback guide](semester/defense/README.md)
- [Current repository PowerPoint (Blender preview)](semester/defense/HealthCar-IoT-Defense.pptx)
- [Previous cinematic demo assets](semester/defense/cinematic/README.md)

The approved 57-second Sketch Edition is prepared for publication; its MP4 and updated PowerPoint are not yet stored in this repository.

## System and results

- [Course overview](semester/README.md)
- [Final report](semester/FINAL_REPORT.md)
- [System architecture](semester/COURSE_ARCHITECTURE.md)
- [Historical replay results](iot/FULL_ACCEPTANCE_2026-11-28.md)
- [IoT implementation](iot/README.md)
- [Component models](components/README.md)

## Run the website

Install Python 3.10 or newer. Open PowerShell in the repository folder and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

Open [the driver view](http://127.0.0.1:8513/v3/drive/) or [the full cockpit](http://127.0.0.1:8513/v3/). The website starts with synthetic telemetry.

[Setup details](iot/HEALTHCAR_V3.md)

The project is a research prototype. Historical replay and illustrative demonstrations are not evidence of validated performance on a live EV.
