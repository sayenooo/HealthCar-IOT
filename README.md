# HealthCar IoT

HealthCar helps EV drivers understand unusual readings and decide what to check. The demo shows five vehicle systems and how historical sensor data leads to an advisory.

- [Watch the low-resolution Blender preview](semester/defense/cinematic/HealthCar-Cinematic-Preview.mp4)
- [Download the three-slide PowerPoint with the preview embedded](semester/defense/HealthCar-IoT-Defense.pptx)
- [Render Full HD and update the PowerPoint](semester/defense/cinematic/README.md)

## Run the website

Install Python 3.10 or newer. Open PowerShell in the repository folder and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

Open [the driver view](http://127.0.0.1:8513/v3/drive/) or [the full cockpit](http://127.0.0.1:8513/v3/). The website starts with synthetic telemetry.

[Setup details](iot/HEALTHCAR_V3.md) · [Course report and architecture](semester/README.md) · [Historical replay results](iot/FULL_ACCEPTANCE_2026-11-28.md)
