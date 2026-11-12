# HealthCar

**EV Health Monitoring and Predictive Maintenance · research project**

HealthCar studies five EV components through **A — Health Monitoring** and **B — Predictive Maintenance**. It describes current measured behavior and forecasts specific measurable targets. The driver makes maintenance decisions.

## Current checkpoint — 12 November 2026

Latest: [G5 cross-Python verification](reports/g5_cross_python_replay_20261112/README.md) **PASS**: the full 12-step workflow succeeded on Python 3.12.16 and 3.13.5 using the same five pinned archives, and all five normalized runtime streams have identical SHA-256. No new independent EV-component acceptance or single-vehicle integration is claimed.

Earlier: Latest: [G5 full 12-step offline replay](reports/g5_full_replay_20261112/README.md) **PASS** on 12 November 2026 (Python 3.13.5): all five pinned original research packages matched, all twelve engineering checks exited successfully, and a bounded [source-aware demo](docs/RESEARCH_DEMO.md) was generated with output SHA-256 checks. The documented integration environment recommends Python 3.11/3.12, so that interpreter-specific rerun remains open. This is not single-EV integration or final EV acceptance. Earlier [Charging integration evidence](reports/charging_runtime_20261112/README.md) remains unchanged.

[Engineering interface/replay check](reports/integration_20261106/README.md): 111 tests passed; 776,301 saved events checked across five components; malformed Battery streaming inputs now abstain safely. This does not close final vehicle integration.

[Common component runner](docs/COMPONENT_RUNNER.md): one offline command verifies all five research components in isolated copies of the original packages. Imported code, protocols and source metadata are versioned in this repository.

[Task-aware result API](docs/COMPONENT_RESULT_API.md): 180 tests passed; eight-step offline verification passed. Separates current measurements, predictions and unavailable inputs; preserves source identity and the meaning of charging-session risk.

[Battery voltage runtime](docs/BATTERY_RUNTIME.md): 222 tests passed; all eight verification steps passed. Completed-window measurements now run through the frozen BMW model directly into the common result API, with isolated trip history and explicit invalid-input handling.

**Active work: Battery EV Validation. Status: ACTIVE; full component acceptance pending.**

Initial selected A/B research has been executed for all five components. Each result has its own source domain and limitations. Some ML candidates did not beat a baseline; those results are retained. Component replay exists; final system integration remains open.

| Component | Completed research scope | Repository availability |
|---|---|---|
| [Battery](components/battery/README.md) | Road voltage; laboratory SOH; scoped EV reference-capacity; ongoing EV anomaly development | Initial code/results and [29 October validation checkpoint](components/battery/ev_validation/GITHUB_CHECKPOINT.md) |
| [Motor](components/motor/README.md) | Laboratory bearing classification and +300 s vibration forecasting | Code, compressed derived tables and held-out results; forecast ML did not beat baseline |
| [Inverter](components/inverter/README.md) | Vce monitoring/forecasting on four laboratory IGBT devices | Execution scripts + provenance; data/models in pinned package |
| [Thermal](components/thermal/README.md) | Temperature tasks on four CUPRA Born | Execution scripts + provenance; data/models in pinned package |
| [Charging](components/charging/README.md) | Controlled current response; future technical session termination code | Execution scripts + provenance; data/models in pinned package |

Use [component milestones](docs/COMPONENT_MILESTONES.md), the [10-task registry](plans/capability_registry.csv), and [next gates](plans/NEXT_RESEARCH_GATES.md).

### Latest battery development

**5 November:** [feature augmentation v11 completed](components/battery/ev_validation/reports/experiments/20261105_feature_augmentation_v11/REPORT.md). Six candidates, all 347 EVs, 719 verification checks. Primary inner-selected Recall/FPR: brand1 **70.00%/7.74%**, brand2 **56.25%/6.06%**, brand3 **66.67%/7.69%**. Only brand1 meets all primary development gates. The separate combined-feature comparison meets numeric gates for brand1/brand3 but fails brand2; no posthoc substitution or full acceptance.

**4 November:** [conditional response v10 completed](components/battery/ev_validation/reports/experiments/20261104_conditional_v10/REPORT.md). Eight fixed variants, all 347 EVs, 177 independent checks. Ridge/full/q90 reaches Recall 73.33% and FPR 7.74% on brand1; brand2 and brand3 fail. No variant passes all profiles, and v10 is not accepted as a global replacement.

Previous v9 reference:

| NC2023 profile | EVs | v9 Recall | v9 FPR | Decision |
|---|---:|---:|---:|---|
| brand1 | 198 | 56.67% | 6.55% | Recall below 70% |
| brand2 | 49 | 50.00% | 3.03% | Recall below 70% |
| brand3 | 100 | 55.56% | 8.79% | Recall below 70% |

Gates: ROC-AUC ≥0.75, Recall ≥70%, FPR ≤10%, AP above anomaly prevalence **for each claimed profile**. All 347 NC2023 EVs are exposed development data. v7–v9, unsuccessful transfer and the analysis of 19 persistent misses are preserved. A new fragment from a known EV is not a new independent test vehicle.

The separate INL reference-capacity result remains **PASS_SCOPED** on four VINs: MAE 2.304 Ah vs 4.200 Ah persistence. It does not establish live pack SOH or a failure date. DTI has no model scores; channel mapping, normalization and physical-vehicle independence remain unresolved.

**Next:** the [selection audit and full-history comparison](plans/NEXT_RESEARCH_GATES.md) are complete; prioritize dated fault/service evidence with aligned telemetry and comparable controls. Obtain a compatible independent physical-EV cohort; final acceptance remains open.

## Source-aware research demo (G5 engineering checkpoint)

After a **successful full twelve-step offline run** with the original pinned packages, [build the source-aware research demo](docs/RESEARCH_DEMO.md). It summarizes five independent research-source streams, checks their result scope, and preserves unavailable states and provenance. This reporting layer does not represent one physical EV, establish EV-component acceptance, or complete G6 validation.

## Verify saved results

Historical core, from the repository root:

```bash
python -m pip install -r requirements.txt
python scripts/run_iteration19_release_audit.py
python -m pytest -q
```

Latest battery checkpoint, in its own Python 3.12 environment:

```bash
cd components/battery/ev_validation
python -m pip install -r requirements.txt
python scripts/verify_oct29.py
python scripts/verify_error_analysis.py
python scripts/check_dti_schema.py
```

These commands verify retained evidence; they do not train a new model or create independent validation. [Checkpoint instructions](components/battery/ev_validation/GITHUB_CHECKPOINT.md) describe reproduction and intentionally omitted files.

Initial Battery and Motor commands remain in their READMEs. Battery imports six shared laboratory modules from root `src/healthcar/`; run it from this full repository. Inverter, Thermal and Charging execution code is now imported with source hashes. Run all five component checks using the [common offline runner](docs/COMPONENT_RUNNER.md); frozen data/models remain in the pinned original packages.

## Repository map

- `components/`: component entry points, evidence, current battery validation.
- `plans/`: original v2.0 PDFs and current task/gate registries.
- [Milestones](docs/COMPONENT_MILESTONES.md): supported results and open work.
- [Historical release materials](docs/archive/release20/README.md): old presentation, report and manifest.
- `src/`, `scripts/`, `notebooks/`, `results/`: retained earlier research pipelines.
- [Cleanup record](docs/REPOSITORY_CLEANUP_2026-11-01.md): changes and verification.

The [Motor laboratory runtimes](docs/MOTOR_RUNTIME.md) now compute shared results directly from completed-record features, with separate bearing histories and frozen-model replay verification.

The [Inverter runtime](docs/INVERTER_RUNTIME.md) now returns current Vce monitoring and 60-second forecasts from the original laboratory capture features, with pinned session identity and atomic handling of model failures.

The [Thermal runtime](docs/THERMAL_RUNTIME.md) now assesses temperature against the previous snapshot’s prediction and issues 30/60/120-second forecasts, with independent recording-segment history and explicit freshness checks. See the [verification evidence](reports/thermal_runtime_20261112/README.md).

The [Charging runtimes](docs/CHARGING_RUNTIME.md) now issue signed-current expectations/assessments and technical session termination-code probabilities. History includes only outcomes both ended and reported before issuance, with an explicit feed-completeness assertion.

## Evidence boundaries

Keep laboratory cells, bearings, IGBT devices, EVs and charging points as separate physical assets. Research execution, useful model improvement, EV-component acceptance and live operation are separate statuses. Unavailable functions report their limitation rather than a healthy state or zero risk.

No full-vehicle diagnosis, universal fleet generalization, validated road failure probability or live connected-car operation is claimed. Provenance and attribution remain in source manifests and component reports. Source owners retain their rights. The [Master Plan](plans/00_master_plan.pdf) covers all five components.


