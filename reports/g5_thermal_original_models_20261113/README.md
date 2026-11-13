# Thermal frozen model interface verification — real original research ZIP (13 Nov 2026)

## Original archived models: PASS, 16 / 16

An independent **local Python 3.13.5 execution** re-opened the original `HealthCar_Thermal_Research_Package(2).zip`, rehashed the entire 183 MiB/MB-class archive and required SHA-256 `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`. The original embedded evidence manifest was checked against the 16 individual saved bundle SHA-256 hashes, **before** joblib deserialization. Every object could be loaded; no bundle was reconstructed or refit.

| Check | Observed result |
|---|---|
| Total frozen CUPRA models | **16 / 16 PASS** |
| Original vehicle identifiers | **4** — CUP2, CUP3, CUP4, CUP5 |
| Original frozen horizon contracts | **10, 30, 60, 120 seconds** per vehicle |
| Selected Random Forest delta model bundles | **14** |
| Persistence model bundles | **2** |
| Input model feature schema | **8** declared causal numeric feature names, checked against original |
| Original model research source commit / domain / version | **16 / 16 match original frozen protocol** |
| Original empirical residual band / monitoring threshold metadata | finite and valid for every applicable model |
| Call of each learned regressor's `predict` with **artificial** 1×8 numeric values | **14 / 14 returned finite shape-(1,) outputs** |
| Model training or retuning | **none** |

This verifies loading the *actual* original 16 frozen model artifacts, their immutable identity, correct contract and numerical inference interface. It is **not** an evaluation of predictive accuracy on original CUPRA rows, and is absolutely **not** independent coolant-fault validation. Persistence bundles require no trained estimator `predict` call; their interface identity was checked as the original frozen model family.

Local model preflight reported `status=passed` after approximately **2.74 seconds** using Python 3.13.5. An aggregate JSON result was written in the private local working container, without uploading source data, joblib/model binaries or per-record predictions. This was an **independent original-bundle check**; the exact GitHub-committed `scripts/preflight_thermal_frozen_models.py` has the equivalent logic but has **not** been independently executed under a passing GitHub workflow at the checkpoint. A separate `tests/test_preflight_thermal_frozen_models.py` now tests synthetic valid and tampered archives; these tests need functional CI runners before a GitHub PASS can be claimed.

## How to reproduce in an approved environment

```bash
python scripts/preflight_thermal_frozen_models.py \
  --original-thermal-zip /private/HealthCar_Thermal_Research_Package_2.zip \
  --report /private/fresh-thermal-model-interface-report.json
```

Requires the original PINNED immutable package plus NumPy, scikit-learn and joblib from the project's research requirements; **does not require PyArrow**, since no Parquet rows are decoded. Do not load joblib from any other untrusted archive.

The earlier [29-member original archive preflight](../g5_thermal_original_zip_preflight_20261113/README.md) separately confirms whole-package/source/model integrity without deserialization. The new model interface check is **additional evidence**, not a replacement for full original feature → model → four-horizon output replay.

## Still open

- GitHub Actions jobs on the current Draft PR have `runner_id=0`, empty steps and no retrievable execution logs; repository/account runner allocation failure must be diagnosed without falsely blaming a Python assertion. Jobs cannot legitimately be labelled CI PASS.
- The local Python container lacks PyArrow/fastparquet. The full source-aware `prepare_thermal_verified_input.py` plus `run_thermal_new_input.py` has **not** run on original CUPRA records and cannot pass until the original Parquet is read and actual model outputs are compared.
- Latest-branch full five-original-package 12-stage G5 and a separately repeated G6 with RAM/time remain OPEN. Original 900-second Thermal limit caused the last complete attempt to FAIL; writing partial results is not success.
- There is **no independent physical EV cooling-system fault/control ground truth** in these checks. No production EV health score, fault probability, or fault-recall metric is established.

Branch remains Draft PR #14; `main` unchanged.
