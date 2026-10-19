# Motor — HealthCar component research milestone 01

**Research milestone:** C1–C6 executed for **selected laboratory-bearing subproblems only** (19 October 2026).  
**Field validation:** NOT completed for a traction motor installed in an EV.  
[Component subplan (RU)](../../plans/02_motor_subplan.pdf) · [Original research package notes (RU)](README_RU.md) · [Master Plan](../../plans/00_master_plan.pdf)

## How it fits HealthCar

This component has both permanent HealthCar module branches, researched on different laboratory assets:

| HealthCar module | Evidence and target | Held-out result | Scope |
|---|---|---|---|
| **A — Health Monitoring** | Paderborn motor-drive bench bearings; classify documented current bearing state from vibration or current features | Bearing-balanced macro F1: **vibration 0.748**, currents **0.631**, fusion **0.619** across 12 physical bearings | Laboratory bearing condition classification, **not** in-car EV fault diagnosis |
| **B — Predictive Maintenance** | PRONOSTIA: forecast future log1p(horizontal vibration RMS) **300 seconds** ahead using observed history | Mean-bearings MAE: selected procedure **0.04732**, tuned simple baseline **0.04069**; nominal 90% interval coverage **81.8%** | Laboratory future vibration indicator, **not** RUL, future EV failure or failure probability |

**The simple baseline was better on B.** It is retained as a negative research result; there is no claim that ML improved predictive maintenance. The two datasets are separate physical bearing cohorts, not one vehicle history.

## What is completed versus still open

- **C1–C2** — task definitions and selected source-cohort ingestion and provenance audit.
- **C3** — held-out independent-bearing monitoring evaluation for the selected condition task.
- **C4** — held-out 300-second vibration-indicator forecast, including an unsuccessful ML-vs-baseline comparison.
- **C5** — recorded replay outputs and shared HealthCar result contract in the laboratory research context.
- **C6** — versioned scripts, frozen protocol/results, QA and limitations.

These statements close **the initial research milestone**, not all future motor objectives. **Still required:** validation on a genuine EV traction motor or an explicitly justified transfer protocol; prospective alert evaluation; more independent physical assets; a valid degradation-to-event/RUL target where data exist; reliable calibration under domain shift; integration and final G6 tests for a whole vehicle.

## Reproduce the preserved results (no network required)

Requires Python and the pinned dependencies in `requirements.txt`, preferably in a component-specific virtual environment.

```bash
python -m pip install -r requirements.txt
python scripts/restore_published_results.py
python scripts/verify_motor_execution.py
```

The release stores compressed **derived feature tables** and **frozen saved outputs** with SHA-256 records, not source raw high-frequency CSV/MAT or serialized `joblib` model files. The restore script validates and restores six artifacts into their expected relative locations; independent checks re-score the frozen outputs. **The validation does not constitute a new model-training run.**

To actually retrain all models and rebuild outputs (can be computationally expensive):

```bash
python scripts/train_motor_models.py
python scripts/verify_motor_execution.py
```

Detailed source-ingestion tools remain under `scripts/` and require separately obtained licensed Paderborn and PRONOSTIA source archives. Full source extraction was not repeated as part of this GitHub publishing step. See `reference/` for source manifests and `EVIDENCE_SHA256.json` for hashes of the full supplied ZIP package (some of its raw sample files are deliberately not committed).

**QA clarification:** The supplied original research package records 73 checks, including an optional cross-component contract check. When examined in an isolated Motor folder, **72 checks** ran successfully. That difference is expected if the neighboring Battery execution file is absent.

## Provenance and licensing

- **Paderborn Bearing DataCenter**, electromechanical test bench, CC BY-NC 4.0 attribution / non-commercial terms; not confirmed generalization to EV traction drives.
- **PRONOSTIA / FEMTO-ST**, IEEE PHM 2012 Challenge, independent accelerated test bench; refer to original dataset and redistribution terms.
- Source information and exact reference commits/hashes are retained in `reference/`, `results/motor_dataset_passports.json` and `README_RU.md`.

No verified in-car failures, prospective breakdown labels or OEM thresholds are introduced by these experiments.
