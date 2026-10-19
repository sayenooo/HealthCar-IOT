# Battery — first HealthCar research component

This directory implements selected subproblems **A · Battery Health Monitoring** and **B · Battery Predictive Maintenance** as two independent, evidence-limited research pipelines.

- [Battery research summary (RU)](README_RU.md)
- [Results, limitations and reproduction guide (EN)](README_EVIDENCE.md)
- [Battery component subplan (RU PDF)](../../plans/01_battery_subplan.pdf)
- [Full HealthCar master plan (RU PDF)](../../plans/00_master_plan.pdf)

## Research evidence

**Monitoring:** BMW i3 road-trip pack-voltage estimation, with retrospective evaluation on held-out trips and statistical review flags. The selected model's combined MAE is **1.420 V**, while a simple electrical Ridge reference has **1.143 V**. These observations are **not** diagnosed vehicle failures.

**Prediction:** NASA laboratory cell capacity / SOH forecasts at +1, +5, and +10 cycles; CALCE external laboratory interval checks. Laboratory batteries and road vehicles are **distinct physical assets**.

**Status:** C1–C6 completed for the selected research scope, **not** for general EV field deployment or full battery failure prediction. Other HealthCar components are separately planned.

## Reproduce

From this directory, in a dedicated Python environment:

```bash
python -m pip install -r requirements.txt
python scripts/fetch_sources.py
python scripts/run_battery.py
```

Raw third-party CSVs, large generated traces and model binaries are not committed. The downloader verifies fixed upstream Git blob hashes; do not bypass mismatches. See the evidence guide for the precise reproducibility boundary.

Future component research follows the same package structure under `components/<component>/`, progressively integrated through the shared HealthCar architecture.
