# Battery v11 — independent offline brand2 processed-only replay

**Draft / Development only — 15 Nov 2026. Not scientific EV acceptance.**

This small, separately reviewable branch builds **one** saved NC2023 brand2
`old__et` model from the existing, SHA-256-frozen 49-row, 324-feature processed
CSV in the repository. Unlike the canonical PR #33 three-profile fitter, this
partial command deliberately **does not** require or pretend to have read the
1.48 GB original NC2023 `battery_brand*.tar.gz` archives.

## Why the partial path is legitimate

* Uses exactly the **unaltered** PR #33 `preflight()` and `fit_profile()`
  implementations. The frozen original feature CSV, feature-name list,
  old-role code and inner-only 60-choice selection are hash checked.
* The frozen `policy=all` plurality selects **brand2 `old__et`**; no
  outer-label-driven method switching.
* Seed 20261115 produces **37 fit cars** (16 fault-labeled, 21 normal) and
  **12 normal-only calibration cars**, exact original calibration ID hash
  `606652997b35be1b3b42dc8ffb9c33731849285a1540f340403011365bb8bfdc`.
* Original v11 `ExtraTreesClassifier(n_estimators=300,
  min_samples_leaf=2, max_features=.5, class_weight='balanced',
  random_state=20261105,n_jobs=1)`, normal-only finite-sample 90th percentile
  cutoff, strict `score > threshold` decision.
* Loads only its own freshly fitted **trusted-local** joblib for execution
  smoke, replays all 12 original calibration scores within `1e-12`,
  and **publishes `manifest.json` last**. Interruptions/failed smoke produce
  no complete manifest.
* A separate `--verify-only` command re-hashes the saved candidate, builder,
  protocol, original frozen input, seed membership, score-vector SHA-256,
  and cutoff **without loading any pickle/joblib**.

## Run on Windows in the exact PR branch checkout

Use the existing Python 3.12 + original Battery research pinned packages.
From this checkout's repository root:

```bat
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\fit_battery_v11_brand2_processed_only.py --plan-only
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\fit_battery_v11_brand2_processed_only.py --out "%USERPROFILE%\Documents\HealthCar_battery_brand2_processed_candidate_001"
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\fit_battery_v11_brand2_processed_only.py --verify-only --out "%USERPROFILE%\Documents\HealthCar_battery_brand2_processed_candidate_001"
```

If the G5 virtual environment is missing or has different packages, use a
separate Python 3.12 environment with `components/battery/ev_validation/requirements.txt`
and pytest. The script never installs packages or alters the historical G5
environment. **Never reuse an existing output directory**; a failure leaves
partial forensic artifacts and needs a *new* numbered folder.

Test the actual source-only regression with:

```bat
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" -m pytest -q tests\test_fit_battery_v11_brand2_processed_only.py
```

## Evidence status and boundaries

A prior independent local Python 3.13.5 original-processed-data replay
already trained a brand2 model from frozen matching source SHA and produced
12 calibration scores; its SHA-attested model is preserved separately as
`HealthCar_BRAND2_V11_PARTIAL_DEV_20261115.zip` in the user conversation.

**This new branch's standalone launcher and tests are committed for
reproduction, but have not yet completed a fresh Windows Python 3.12 run or
green GitHub Actions CI.** Do not cite the prior separate replay as a PASS for
this newly committed implementation. The test code explicitly fits the
real frozen 49-EV brand2 model and asserts the saved verifier refuses
a tampered model binary; *passing that test on Windows is a still-open gate*.

The output has its own schema
`healthcar.battery.v11.brand2_processed_only.v1`, never the complete
three-profile `healthcar.battery.v11.final_development_candidate.v1`
manifest. It is **not** accepted by the three-model verifier because it
correctly contains only one source-specific candidate.

The original v11 development brand2 Recall **56.25%** remains **below 70%**.
This partial training does not create new held-out cars or labels, improve
the frozen development results, validate raw-archive provenance, establish
fault timing, or pass independent physical EV testing. brand1
`combined__et` and brand3 `combined__logistic` still require the original
raw-response sources for the canonical fitter. G5/G6 full acceptance stays
**OPEN**. No production deployment or full-vehicle health score is claimed.

Do not merge into `main` or replace PR #33 canonical workflow until
the read-only receipt and actual source-only tests pass on pinned 3.12.

## 15 November — hard-pinned published-original gate (new)

The original PR #34 code checked self-consistency of the locally checked-out
source, `feature_augmentation_v11_freeze.json`, and the original v11
`EVIDENCE_SHA256.json`. Self-consistency is **not** sufficient when an
untrusted fork can rewrite both source and its local checksums together.
The partial model builder now checks four independently recovered, frozen
original-source identities **before any model fitting or saved receipt
verification**:

| Frozen source | Immutable expected digest |
| --- | --- |
| brand2 49-EV processed CSV | SHA-256 `0005b9f74c46a8cde02d92dbaeb6df2b47edc391157b7a1ad81971e861176092` |
| 324-feature ordered name list | SHA-256 `2bb1480021026a8be7fec9dabbc8943ea458e8f38591f8edbaf3049c7c819cf2` |
| v11 original 60-row inner choice CSV | SHA-256 `660588f1f1fd9c029a3d1de082480298a2350c3c2afb1a11b36ccd47e21692a0` |
| v11 original freeze protocol JSON | Git blob SHA-1 `1549974a26b74030b8f09969886d16b4fd46e496` |

The original code's SHA-pinned full-feature/selection checks still run.
The new extra gate rejects changed authentic-looking CSVs, rewritten local
freeze manifests, and modified frozen inner choice evidence. It does not
change the model algorithm, original feature values, selection, number of
vehicles or original acceptance thresholds.

Three regression tests added to
`tests/test_fit_battery_v11_brand2_processed_only.py` cover the changed
brand2 source SHA, fabricated self-consistent selection hash and changed
freeze blob identity; these need execution on a Python 3.12 installation.
**The exact new source and Python tests have not been executed on a Python
runtime in this connected session**, and GitHub CI green is not claimed.

Scientific limits are unchanged: this remains **one** development-only
profile without raw original archives, without independent incident-labeled
vehicles, and without final G5/G6 acceptance.
