# HealthCar — Battery EV validation, 22 October 2026

Start with `REPORT_RU.md` and `validation_state.json`.

**Status: ACTIVE. Full battery EV validation is not passed. Integration remains disabled.**

This continuation recovers the original experiments, compares 15 candidate methods, develops operating points, performs a frozen external source-group test and investigates source-specific modeling. All failures and all model-selection history are retained. A successful development comparison is not an independent PASS.

## Reproduce the disclosed experiments

Python 3.12. Install `requirements.txt`, then run from the package root:

```bash
python scripts/reproduce.py ../healthcar_reproduction_20261022
```

The destination must not exist. This creates a new working copy, runs v4/v5/the external test/v6, verifies results, and compares all vehicle predictions to the archived outputs. This is numerical reproduction of disclosed results, not fresh validation. Default threads are limited to one for reproducibility.

For verification of the archived package only:

```bash
python scripts/verify_results.py
```

## Included evidence

- `data/processed`: verified previous brand1 snippet/vehicle features, brand2 vehicle features, and newly extracted brand3 vehicle features.
- `data/splits`: whole-vehicle roles for every experiment.
- `protocols`: pre-run specifications and immutable code/data/role hashes.
- `reports/experiments`: complete candidate comparisons, individual predictions, interval estimates, and all failures.
- `models`: the external-test experimental model and its threshold frozen before test scoring; not a production model.
- `reports/verification`: independent arithmetic, role isolation and model replay checks.
- `reference/capacity`: unchanged historical four-EV capacity-forecast evidence, reproduced numerically; not a new capacity test.
- `docs/DATA_REQUEST_EN.md`: a prepared, unsent request for additional independent data and cross-release identity clarification.

## Optional primary-data audit

The raw archives are not duplicated in this ZIP. Their published metadata, checksums and acquisition code are included:

```bash
python scripts/fetch_sources.py brand3 prior_evbattery3
```

Use `audit_release_overlap.py NEW_BRAND3_ARCHIVE OLD_EVBATTERY3_ARCHIVE` to reproduce the overlap audit. This audit only checks exact shared signals and cannot establish physical VIN identity across anonymized releases. Preparation scripts refuse to silently overwrite source audits; run source reconstruction in a new copy without the corresponding generated audit files.

## Data and attribution

Zhang et al., Realistic fault detection of li-ion battery via dynamical deep learning, Nature Communications 14, 5940 (2023), DOI 10.1038/s41467-023-41226-5. Data: Figshare 23659323, CC BY 4.0. Prior-release overlap audit: He et al., EVBattery, Figshare 23301881, CC BY 4.0. Source metadata are preserved. Derivative feature tables remain attributed to these sources; this project does not relicense them.

INL/DOE reference-capacity evidence is retained from the earlier HealthCar validation package with its original scope restrictions. No manufacturer, physical failure-onset or live-deployment claim is added.
