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

## 2026-11-15: real processed NASA capacity series audited

The processed `components/battery/data/processed/nasa_capacity.csv` was
read from the connected original GitHub branch. Its Git blob SHA-1
`adbecc26dd2b695e14d1f705d69e01b83c205395` was **independently
recomputed from the retrieved raw ASCII content** and matched.
The resulting processed CSV SHA-256 is
`13f8428ec929e6a1f70b5ee4bcbf54fc15baaa4151314b05ea2a7afe609574b1`.

Actual row-level checks (not synthetic data):

| Lab cell | Recorded discharge cycles | First/last capacity (Ah) | Relative SOH at final cycle | Upward capacity steps |
| --- | ---: | --- | ---: | ---: |
| B0005 | 168 | 1.856487 / 1.325079 | 71.38% | 36 |
| B0006 | 168 | 2.035338 / 1.185675 | 58.25% | 27 |
| B0007 | 168 | 1.891052 / 1.432455 | 75.75% | 47 |
| B0018 | 132 | 1.855005 / 1.341051 | 72.29% | 21 |

**636/636 records across four original processed laboratory-cell
series** have finite positive capacity, unique and consecutive
within-cell discharge indexes. **131 observed stepwise increases**
in measured capacity demonstrate that monotone-decreasing
measurement enforcement would silently modify the recorded
capacity trajectory. No diagnosed physical EV fault labels are
present or inferred from these increases.

**Critical source-provenance nuance:** The existing NASA_SECONDARY
dataset passport lists SHA-256
`7edccd38f1f471fa2f6aaddab52b56c907efef0030728448b7641617d5ed9a92`.
This is **not** the SHA-256 of the checked-in processed CSV.
Its exact target (upstream secondary extraction versus another
artifact) has **not been confirmed**, so the project must not
pretend the two are the same checksum or interpret this alone as
source corruption. See the machine-readable report
`reports/battery_nasa_processed_series_audit_20261115.json`,
which records both separately.

New executable source audit
`scripts/audit_battery_nasa_processed_series.py` refuses any
unexpected processed CSV SHA, column/schema, series identity,
missing/disordered discharge cycles, unknown sources or nonfinite
capacity. It does not reject *genuine* non-monotone capacity
measurements. Eight local offline fixture tests ran: **8/8 PASS
on Python 3.13.5**. The exact executed source and test Python Git
blob IDs matched the new committed files. The canonical
`run_battery_v11_final_windows.ps1` now requires this audit
before NC2023 original-source model fitting, and runs its eight
tests in `-TestOnly`.

**Evidence boundary:** Actual processed NASA rows were inspected
through the GitHub connector with a byte identity check, but this
session did **not** re-extract the original NASA `.mat` primary
records, did not execute a full Windows pipeline, and did not
validate an EV battery pack's future SOH or faults.
