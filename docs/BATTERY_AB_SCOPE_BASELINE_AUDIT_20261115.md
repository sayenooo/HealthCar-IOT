# Battery A/B evidence scope audit — 15 November 2026

This checkpoint follows the **19 October master plan and Battery subplan**:
Battery **A** is current battery-voltage / temperature behaviour,
Battery **B** is measurable capacity or relative SOH prediction.
Anomaly fault classification is a separate experiment requiring
verified physical failure events; it is **not** a substitute for both A/B lines.

## Actual saved evidence, not a new model fit

Source files in the unchanged original Battery research component:
- `components/battery/results/task_cards.json` — BAT-A and BAT-B
- `components/battery/results/completion_ledger.json` — C1–C6 marked
  COMPLETE_RESEARCH_SCOPE **for selected measurable tasks only**
- `components/battery/results/monitoring_summary.json` and
  `battery_execution_summary.json` — road BMW pack voltage
- `components/battery/results/nasa_reproduction_check.json`,
  `calce_reproduction_check.json` — saved reproduction receipts
- `components/battery/results/dataset_passports.json` — source/label boundaries
- `components/battery/ev_validation/reports/experiments/20261105_feature_augmentation_v11/summary.json`
  — separate NC2023 **development-only** anomaly experiment

The new **read-only standard-library audit**
`scripts/audit_healthcar_battery_ab_scope.py` checks consistency
between these saved receipts and prints an explicit JSON status.
No source download, training, unpickling, new prediction or external
evaluation is performed. A zero CLI exit indicates coherent **saved
records**, not physical-EV validation or production approval.

## What the actual saved numbers support

| Workstream | Source-specific evidence | Limitation |
|---|---|---|
| A road monitoring | 8 original BMW trips, 547 scored 10-s windows, model MAE **1.419557 V** versus best saved simple electrical Ridge MAE **1.142699 V**, and persistence MAE **1.999273 V** | Selected model MAE is **24.23% higher** than the best simple baseline. Vehicle identity count is unverified; no diagnosed fault events |
| B +1 cycles | NASA 4 laboratory cells, model pooled MAE **0.468695 pp**, drift **0.468695 pp**, persistence **0.565964 pp** | Selected model ties the best simple baseline; this measures laboratory SOH, not EV pack SOH |
| B +5 cycles | NASA model **1.259158 pp**, drift **1.143590 pp**, persistence **1.561513 pp** | Selected model loses to the drift baseline on the recorded held-out samples |
| B +10 cycles | NASA model **1.646448 pp**, drift **1.566252 pp**, persistence **2.287225 pp** | Selected model loses to the drift baseline on the recorded held-out samples |
| Separate external lab source | CALCE: six laboratory cells; saved reproduction receipt reports pass with 1e-4 tolerance | Third-party processed capacity, **primary Excel not re-extracted**; not EV-pack fault diagnosis |
| NC2023 fault development | 347 previously exposed EVs; primary source profiles: brand1 development gate passes, brand2 and brand3 recall gates fail | No fresh independent physical-fault validation; no full Battery EV acceptance |

**Avoid post-test selection bias:** The baseline comparisons describe
the **already saved outcomes**. Do **not** retroactively select a new
model based on the held-out results and then call those same observations
an untouched independent test. A future candidate choice requires a
fresh development protocol and genuinely independent evaluation.

## Reproducible execution

From the GitHub PR #33 checkout:

```bash
python scripts/audit_healthcar_battery_ab_scope.py --repo .
python -m pytest -q tests/test_audit_healthcar_battery_ab_scope.py
```

The Windows `scripts/run_battery_v11_final_windows.ps1` now
includes the read-only A/B audit before the NC2023 final-fit preflight
and adds its source-only tests to `-TestOnly`.
It does not download outside sources or claim acceptance.

**Provenance:** Eight synthetic adversarial local tests were run
and **8/8 passed** on Python 3.13.5 with exact Git SHA-1 blob parity
between the local tested script/tests and the committed PR copies.
This does **not** constitute an execution of the *entire* pinned
Python 3.12 Windows suite or original raw-source replay. The connected
GitHub saved summary/receipt values were also read independently and
cross-checked for the eight core monitoring fields and three NASA
horizons.

## Next honest engineering gates

1. **Do not block all Battery work** on NC2023 brand2/3 recall.
   A/B source-bound replay remains meaningful research output.
2. For A: preserve original selected and stronger simple baseline
   comparisons. Require a new physically independent EV cohort,
   vehicle identifiers, input-unit parity and a frozen alert budget
   before claiming deployment on a new vehicle.
3. For B: preserve NASA/CALCE laboratory cell domain and use honest
   horizon-specific baselines. Re-extract/validate original capacity
   data where primary sources are available; do not report BMW/EV
   pack SOH from laboratory-cell history.
4. For NC2023: continue separate original-source model-fitting and
   hold-out physical fault-label validation; its 347 development EVs
   cannot be reused as a newly independent fleet.
5. For HealthCar G5/G6: source-scoped research replay can advance
   with explicit per-component statuses, but **full system acceptance
   remains OPEN** until original-source integration and independent
   scope checks pass.

**Final status:** Battery A/B = **SCOPED RESEARCH SAVED**;
Battery NC2023 diagnosis = **DEVELOPMENT ONLY, VALIDATION OPEN**;
full EV Battery and G5/G6 acceptance = **OPEN**.
