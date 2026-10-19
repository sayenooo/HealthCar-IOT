# HealthCar — Comprehensive EV Health Monitoring and Predictive Maintenance System

**BDAPP · modular ML research · October 2026**  
**Goal:** Develop a reproducible machine-learning system that processes available electric-vehicle measurements, monitors the current condition of critical components, flags unusual behavior, and — where longitudinal evidence supports it — predicts measurable degradation or well-defined future events. Results are communicated as evidence-based owner guidance; all maintenance decisions remain with the driver.

## Permanent system architecture

**Two top-level modules for every major component:**

- **A · Health Monitoring:** observe current signals in their operating context, estimate expected behavior, and flag anomalies for review (not automatically confirmed faults).
- **B · Predictive Maintenance:** forecast well-defined future targets, such as measurable degradation or validated events, and report uncertainty and applicability.

| Component | A · Monitoring | B · Predictive Maintenance | Research status |
|---|---|---|---|
| Battery | Pack-voltage deviations under road operating conditions | Laboratory capacity / SOH forecasts at +1/+5/+10 cycles | **First component research package complete within its stated scope; no full-vehicle diagnosis** |
| Electric motor | Paderborn laboratory bearing-state monitoring | PRONOSTIA 300-second future vibration-indicator forecasting | **First motor-bearing research milestone C1–C6 executed; EV traction-motor validation pending** |
| Inverter | Electrical and thermal operating behavior | Power-electronic aging / defined events | Planned; dataset audit pending |
| Thermal management | Temperature and cooling response | Future temperatures, justified threshold events and eventually defects | Planned; dataset audit pending |
| Charging system | Charging-session profile and interruptions | Future interruption or deterioration of a specified subsystem | Planned; dataset audit pending |

### Plans and iteration workflow

- [**Master Project Plan — v2.0 (RU)**](plans/00_master_plan.pdf): system goal, G1–G6 milestones, common interfaces, research validation, integration.
- [**Component plans (RU)**](plans/README.md): Battery, Motor, Inverter, Thermal Management, Charging.
- [**Battery research component**](components/battery/README.md): completed selected A/B experiments and replay, with scope limits.
- [**Motor-bearing research component**](components/motor/README.md): two executed A/B laboratory-bearing experiments, retained negative forecast comparison and evidence limits.
- [**Research milestone tracker**](docs/COMPONENT_MILESTONES.md): what is complete, what remains to be validated on an EV.
- [**Capability tracking**](plans/capability_registry.csv): statuses and missing evidence for each module/component pair.

**Development cycle:** master plan → component subplan → task card → data audit → baseline and ML experiment → held-out evaluation → unified result contract → system integration. No new model is declared validated without suitable held-out evidence.

## Current preliminary evidence

The battery research package contains **two independent research tracks**:

1. **Battery Monitoring (BMW i3 road data):** mean pack-voltage estimation and statistical review flags on 8 trips / 547 scored 10-second windows. Selected-by-validation MAE 1.420 V; the *electrical Ridge baseline* performed better on the held-out combined result (1.143 V). Neither figure measures fault-detection accuracy.
2. **Battery Predictive Maintenance (NASA / CALCE laboratory data):** +1/+5/+10-cycle laboratory SOH forecasts, external laboratory interval tests and replay. Laboratory cells are **not** linked to the BMW vehicle and do not establish SOH of that EV pack.

**Motor research milestone (Paderborn / PRONOSTIA):** A = laboratory bearing-state classification, held-out macro F1 **0.748** (vibration), **0.631** (current) and **0.619** (fusion), across 12 Paderborn bearings. B = forecast the future vibration indicator **300 seconds** ahead on 6 PRONOSTIA bearings; selected procedure MAE **0.04732**, while the stronger simple baseline achieved **0.04069** (log1p-RMS scale). Nominal 90% intervals covered about **81.8%**. **The selected forecasting approach did not beat the baseline.** These results do not establish EV traction-motor RUL, field failures or vehicle-level diagnosis.

Historical [operating-power BMW research](docs/DATA_PROVENANCE.md) from the earlier iteration remains available in the existing `src`, `scripts` and `results` directories. It represents another operating behavior subproblem, not a component-level proof of failure prediction.

**Explicitly not claimed:** diagnosed EV component failures, validated fleet-level generalization, calibrated probabilities of road vehicle failure, OEM maintenance thresholds, a unified battery SOH of the BMW, or live connected car inference.

## Reproducing existing and component-level experiments

Previous core repository audit:

```bash
python -m pip install -r requirements.txt
python scripts/run_iteration19_release_audit.py
python -m pytest -q
```

Battery component research (separate environment recommended to preserve historical version pins):

```bash
cd components/battery
python -m pip install -r requirements.txt
python scripts/fetch_sources.py  # fetch externally hosted primary BMW and derived CALCE CSV files, verify fixed Git blob IDs
python scripts/run_battery.py
```

Motor component research (isolated environment; compressed, hash-verified derived data included):

```bash
cd components/motor
python -m pip install -r requirements.txt
python scripts/restore_published_results.py
python scripts/verify_motor_execution.py
# For a fresh computationally heavier train/held-out test run:
# python scripts/train_motor_models.py
```

The repository stores **source code, small derived inputs, protocols and selected evidence**. Large generated traces, model binaries, and externally licensed raw road CSVs are intentionally not duplicated in Git. `components/battery/scripts/run_battery.py` reproduces generated result files after the verified inputs are available. `components/battery/README_EVIDENCE.md` explains retained and regenerated artifacts.

## Scientific and data provenance

- BMW i3 road operating and voltage data: [third-party source mirror](https://github.com/HardikJain98/Temperature-Prediction-in-EVs) (the number of independent EV vehicles is unverified).
- NASA PCoE Battery dataset: [NASA repository](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/), with published secondary capacity extraction in existing research.
- CALCE: [University of Maryland CALCE](https://calce.umd.edu/data); the current laboratory evaluation uses a separately published *derived* cycle table.

**Do not combine distinct physical assets as a single vehicle history.** Engineering work and model claims remain bounded by their source domains. Original source rights and licences remain with their respective owners.
