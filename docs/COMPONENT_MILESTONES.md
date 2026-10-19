# HealthCar — research milestones and open validation gates
**As of 19 October 2026 · BDAPP · single overarching goal, two permanent modules**

This status document distinguishes (1) **experiment execution**, (2) **validation for an actual EV component**, and (3) **system integration**. A completed research milestone is **not** a deployed, comprehensive vehicle-health function.

| EV component | Module A — monitoring | Module B — predictive maintenance | EV validation | System-level integration |
|---|---|---|---|---|
| **Battery** | Executed: BMW i3 road pack-voltage expected-behavior model and review flags | Executed: NASA laboratory cell SOH forecasts (+1/+5/+10 cycles), CALCE external interval check | **Open** — same-pack or justified cross-vehicle evidence, confirmed outcomes | **Open** — independent research replay exists; not a validated single-car combined diagnosis |
| **Motor** | Executed: Paderborn **laboratory** bearing-condition classification | Executed: PRONOSTIA **laboratory** future vibration-indicator forecast; ML **did not beat baseline** | **Open** — traction-motor field validation, prospective alerts, degradation/event targets | **Open** — shared result contract tested only in research replay |
| Inverter | Planned | Planned | Open | Open |
| Thermal management | Planned | Planned | Open | Open |
| Charging | Planned | Planned | Open | Open |

## Milestone closures — what “completed” means

### Battery — first component research milestone completed (selected C1–C6)
- Road BMW i3 pack-voltage estimation; selected-by-validation MAE **1.420 V**, an electrical Ridge reference scored **1.143 V** on held-out trip data. Review flags are not diagnosed battery defects.
- NASA forecasts are on four separate **laboratory cells**; CALCE interval comparisons use separate laboratory cells. Predictions cannot be assigned to the BMW pack.
- Scripts, results, reproducibility checks and laboratory/road-specific result contract were supplied and checked in the corresponding [Battery package](../components/battery/README.md).
- **Open:** independent field-EV generalization, non-leaking battery SOH ground truth from matching packs, true failure/event predictions, live telemetry validation and user alert policy.

### Motor — first component research milestone completed (selected C1–C6)
- Paderborn: 952 samples from **12 physical laboratory bearings**, evaluated on held-out bearings, vibration macro F1 **0.748**, currents **0.631**, fusion **0.619**.
- PRONOSTIA: **6 physical laboratory bearings**; at horizon +300 seconds, MAE log1p(RMS) **0.04732** for selected procedure vs **0.04069** for tuned simple baseline; 90%-nominal interval coverage **81.8%**. This does **not** provide RUL or calibrated EV motor failure probability.
- Restorable frozen derived data and independent evaluation are in the [Motor component](../components/motor/README.md). Full original high-frequency raw files and large trained binary artifacts are not copied into Git.
- **Open:** transfer to real EV traction-motor measurements, fault taxonomy with verified labels, prospective warning accuracy, true degradation-to-event target, stronger calibration and further independent physical assets.

## Completion gates for future iterations

**G1–G2 · Definition and data evidence.** Maintain 10 separate A/B task cards; identify a specific target, physical asset and data provenance before introducing new model claims. Unavailable capabilities stay open.

**G3–G4 · Reproducible models and component tests.** For each task, freeze baseline, validation groups, test units and success criteria. A negative ML result is a legitimate scientific outcome.

**G5 · Shared HealthCar component interface.** Each output must identify the specific physical asset/source, component, task, observation origin, target and horizon, unit, model version, data quality and supported evidence domain. Do not merge unrelated assets into a fake car history.

**G6 · System evaluation.** Verify end-to-end sequential CSV replay, uncertainty under shift, data dropouts, owner-facing explanations and subsequently permissioned live telemetry of an actual EV. A status of *complete EV-wide system* requires evidence for all claimed component capabilities.

**Current truth:** Two research milestones complete; **zero components** fully validated as monitoring **and** predictive-maintenance systems for actual EVs; **zero** full-EV integrated completion claims.
