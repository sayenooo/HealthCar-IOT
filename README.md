# HealthCar — EV Health Monitoring & Predictive Maintenance Research

> **BDAPP / machine learning research project · research-only prototype**  
> **Not a validated vehicle fault classifier, repair recommender, or onboard safety system.**

## Research goal

Evaluate whether machine learning can (A) identify *unusual operational signals* from measured electric-vehicle telemetry and (B) forecast *laboratory battery capacity degradation* while honestly quantifying generalization, uncertainty, and early-warning limitations.

These are **two independent research branches**; NASA/CALCE cell observations do not belong to the BMW i3 road vehicle.

## Evidence-based results

| Experiment | Evaluation | Result | Correct interpretation |
|---|---|---|---|
| Operational monitoring: BMW i3 | 8 complete held-out trips; 563 derived 10-second windows | Power MAE **2.552 kW** vs train-median baseline **8.087 kW** | Estimate expected *current* operating power, not future faults |
| Operational review policy | Same 8 BMW trips | 39 global-threshold vs 55 speed-conditioned research flags; 24 notices | Alert burden, **not** confirmed fault precision / false-fault-alarm rate |
| Battery SOH: NASA | 4 held-out lab cells; 1 / 5 / 10 future cycles | Selected MAE **0.469 / 1.259 / 1.646 SOH pp** | Laboratory cycle-capacity forecasting, **not** vehicle pack SOH |
| External intervals: CALCE | 6 different lab cells; 5,662 derived cycle records | NASA-fixed coverage **91.1 / 91.9 / 91.8%** | Retrospective empirical coverage from *secondary extracted* CALCE records |
| CALCE online adaptation | Same 6 lab cells | Coverage **93.1 / 93.3 / 93.2%**, but intervals wider | Broader bands do not necessarily justify online adaptation |
| Lab threshold warning: NASA | 4 independent 80%-SOH crossings | 10-cycle mean-drift: **31/40** overlapping positive forecast origins | Research lab threshold, **not** 31 independent failures or an OEM repair threshold |

Data, output definitions, and caveats: [`docs/DATA_PROVENANCE.md`](docs/DATA_PROVENANCE.md) and [`docs/RESEARCH_LIMITATIONS.md`](docs/RESEARCH_LIMITATIONS.md). Audited evidence: [`results/iteration19/FINAL_RESEARCH_AUDIT/evidence_audit.json`](results/iteration19/FINAL_RESEARCH_AUDIT/evidence_audit.json).

## Quick start (Windows / Linux / macOS)

Recommended: Python 3.11+.

```powershell
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/run_iteration19_release_audit.py
python -m pytest -q
```

The audit **recomputes metrics from stored, frozen prediction CSV files** and rejects incompatible cross-asset claims. It does not reconstruct unavailable primary source CSV/XLSX or prove clinical/vehicle fault accuracy.

## Reproduce focused experiments

```powershell
python scripts/run_iteration13_cross_trip.py
python scripts/run_iteration15_cross_cell.py
python scripts/run_iteration18_eol.py
# Requires internet to download the third-party CALCE derived CSV and verify its Git blob SHA:
python scripts/run_iteration17_external_calce.py --download
python scripts/run_iteration19_release_audit.py
```

**Important:** rerunning an experiment may regenerate outputs, so run the audit first against this frozen release. CALCE's row-level CSV is intentionally not bundled; the current release includes its verified published aggregate outcomes. Original 10-Hz BMW CSV and original NASA MAT files are also **not included**. The retained, quantized BMW trip aggregates reflect source observations, with the mixed historical aggregation procedures described in the provenance notes.

## Repository guide

```text
src/healthcar/       Research modules, inference and evidence claim gates
scripts/             Key reproducible experiment entry points
notebooks/           Five selected executed research notebooks
results/iteration13  Road EV held-out evaluation
results/iteration15  NASA unseen-cell SOH forecasts
results/iteration17  CALCE external interval comparison
results/iteration18  Laboratory threshold warning
results/iteration19  Frozen evidence audit / release-gate summaries
data/                NASA extracted capacity and BMW quantized derived windows
tests/               91 focused scientific / regression tests
docs/                Final research paper, slide deck, reproducibility and Q&A
```

## Claims we do NOT make

- No verified fault labels, diagnosed fault severity, false-fault-alarm rate or calibrated failure probabilities.
- No unified SOH score or RUL for the road BMW: laboratory and road assets are unrelated.
- No repair or replacement decisions, OEM thresholds or safety certification.
- No validated cross-vehicle fleet generalization; BMW comprises multiple trips, not independent vehicle identities.
- No 90% interval coverage *guarantee* under serial dependence and dataset shift.

## Primary data sources and attribution

- [Battery and Heating Data in Real Driving Cycles / BMW i3, source mirror](https://github.com/HardikJain98/Temperature-Prediction-in-EVs) — only derived aggregates are committed here.
- [NASA Prognostics Center of Excellence — Battery Data Set](https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/), Saha & Goebel (2007). Retained capacity observations come from a *secondary extraction*, not an independent reprocessing of NASA MAT files.
- [University of Maryland CALCE Battery Research Data](https://calce.umd.edu/data); this release evaluates [a third-party extracted CS2 cycle table](https://github.com/RanitDas21/CALCE_CS2_Battery_SOH_ML), not the original XLSX records.

**Licensing:** this project does not assert a blanket redistribution license for third-party datasets or artifacts. Review source licenses and institutional rules before public redistribution; choose an explicit software license if publishing.

## Delivery

Final English research report, editable PowerPoint, presentation PDF preview and defense speaking notes are in [`docs/`](docs/). Full 19-iteration historical materials are preserved in the separate original Iteration 19 archive; this snapshot is intentionally curated for a clear GitHub portfolio.
