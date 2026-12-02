# HealthCar-IOT

HealthCar monitors EV-related signals and turns them into maintenance advisories. The project includes a browser cockpit, a recorded course demonstration and reproducible historical research across battery, motor, inverter, thermal and charging systems.

| Start here | What to open |
|---|---|
| **Try the website** | [HealthCar 3.0 setup and walkthrough](iot/HEALTHCAR_V3.md) |
| **Prepare the three-minute defense** | [Slides, recordings and offline demo](semester/defense/README.md) |
| **Download the Blender project** | [Cinematic project ZIP, MP4 and keyframes](semester/defense/cinematic/README.md) |
| **Read the course submission** | [Academic report, architecture and evaluation](semester/README.md) |

## Run the demo

Use Python 3.10 or newer. Run this from the repository root on Windows.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_healthcar_v3.ps1
```

On macOS and Linux use `python -m iot.v3.launch`.

| View | Local URL |
|---|---|
| Vehicle cockpit and digital twin | [127.0.0.1:8513/v3/](http://127.0.0.1:8513/v3/) |
| Plain-language driver advisories | [127.0.0.1:8513/v3/drive/](http://127.0.0.1:8513/v3/drive/) |
| Recorded course replay | [127.0.0.1:8513/v3/drive/#demo](http://127.0.0.1:8513/v3/drive/#demo) |

The default launch uses synthetic Road drive and DC fast charge telemetry. The recorded course replay shows how a virtual sensor reading becomes an agent decision, an MQTT acknowledgement and an operator review.

[Gateway-only mode and original model runs](iot/HEALTHCAR_V3.md) · [Classic driver and service views](iot/PRODUCT.md) · [Cockpit audit](iot/HEALTHCAR_V3_AUDIT.md) · [Cockpit test report](iot/HEALTHCAR_V3_TEST_REPORT.md)

## System architecture

Historical research runs replay eight independent source feeds through MQTT. Validated measurements are stored in SQLite, evaluated by source-specific ML and used by a deterministic advisory agent. The course workflow records delivery acknowledgements and requires human approval for simulated maintenance actions.

The cockpit accepts synthetic or gateway telemetry, shows rule-based advisories and displays experimental short-horizon forecasts. The historical study results have their own evidence view. Physical vehicle compatibility and failure diagnosis still require independent validation.

[Research architecture](iot/SYSTEM_ARCHITECTURE.md) · [Course architecture](semester/COURSE_ARCHITECTURE.md) · [MQTT setup and original replay](iot/README.md) · [Product telemetry and advisory flow](iot/PRODUCT.md)

## Research evidence

The full Windows historical replay passed **8 of 8 source gates** and **8 of 8 restart parity checks**. It processed 900,033 input events and produced 934,836 model results. These counts describe replay coverage and reproducibility.

[Full replay validation and match counts](iot/FULL_ACCEPTANCE_2026-11-28.md) · [Held-out evaluation and baselines](iot/COURSE_EVALUATION.md) · [Course workflow verification](iot/COURSE_ACCEPTANCE_2026-11-30.md)

### Component research

| System | Research tasks |
|---|---|
| [Battery](components/battery/README.md) | BMW pack voltage and NASA laboratory state-of-health forecasts |
| [Motor](components/motor/README.md) | Paderborn bearing classification and PRONOSTIA vibration forecasting |
| [Inverter](components/inverter/README.md) | Laboratory IGBT collector–emitter voltage monitoring and forecasting |
| [Thermal](components/thermal/README.md) | Coolant inlet temperature monitoring and forecasting |
| [Charging](components/charging/README.md) | Controlled current response and technical termination codes |

## Repository map

| Location | Contents |
|---|---|
| [iot/v3/](iot/v3/) | Browser cockpit, driver view, simulation and browser tests |
| [iot/](iot/README.md) | Telemetry API, MQTT, inference, advisory agent and integration tests |
| [semester/](semester/README.md) | Course submission and defense materials |
| [components/](components/) · [src/](src/) | Component implementations, shared contracts and research code |
| [docs/](docs/) · [reports/](reports/) · [results/](results/) | Reproduction instructions and retained research evidence |
| [tests/](tests/) | Research regression tests |
