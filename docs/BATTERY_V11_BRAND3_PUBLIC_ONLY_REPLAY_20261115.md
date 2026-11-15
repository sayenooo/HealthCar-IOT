# Battery v11 — real original 55 MB brand3-only development fit (DRAFT)

**Date:** 15 November 2026. **Outcome:** code and tests committed; actual
55 MB archive download, Python 3.12 regression, model training and saved
receipt verification have **NOT run in this assistant session**. This is
**not** independent fault-labelled EV validation, G5/G6 acceptance or a
substitute for the full three-original-archive final development fit.

## What this new path actually does

The original frozen 60-row inner-only selection chose **brand3
`combined__logistic`**, which needs the original brand3 raw **published
processed** charging snippets and one source's 100 frozen 324-feature
vehicle rows. Unlike the full official three-profile fitting, the existing
`fit_profile("brand3", ...)` loads only
`battery_brand3.tar.gz` via the original `extract()` and frozen
normal-response feature transform. Therefore we can reproduce this one
profile with **one 55,469,605-byte original publisher file**, without
downloading brand1 1.19 GB or brand2 237 MB.

Original publisher:
[Figshare NC2023](https://doi.org/10.6084/m9.figshare.23659323.v1),
file ID 41519169, official
https://ndownloader.figshare.com/files/41519169
MD5 `038e953f199bc86f356e03c88098df99`. The original
`data/source_audit/fault_metadata.json`, pinned in v11 freeze, binds
source ID, size and MD5; this PR also hardpins them independently.

The source-only 100-vehicle original cohort has **91 normal** and **9
fault-labelled** EVs (all already development-exposed). The exact frozen
`develop_profiles_v7.roles` with seed **20261116** yields **68 fit**
(59 normal, 9 labelled positive) and **32 normal-only calibration**
vehicles. Original calibration-car list SHA-256:
`a49b903d07079b725bd94d3c34a2c82b7834749e91e594c884e90d6445d04cc8`.
The original v11 frozen 324 feature names and 12 derived normal-response
features are concatenated; the logistic estimator is the **unchanged
v11 hyperparameter choice**, without refit using external labels.

The new
`scripts/fit_battery_v11_brand3_public_only.py`:

1. runs the **existing PR #33 `preflight()`** on ALL frozen source
   byte hashes/choice receipts;
2. separately pins the original brand3 processed CSV, 324 feature-name list,
   inner selection CSV and original source freeze Git blob identity;
3. downloads/resumes **only** the official brand3 tarball when requested;
4. verifies the original source's exact size + publisher MD5 **before**
   fitting or creating model output;
5. invokes the **same original final-development `fit_profile` and
   `response_bundle`** as the canonical three-profile builder;
6. fits only on the frozen 68 EVs, derives 12 response features with normal
   FIT EVs only, and calibrates the strict `score > threshold` rule on
   32 original normal-only EVs;
7. writes model + private source-response `.npz` and its metadata outside
   Git, verifies a freshly fitted trusted-local joblib by recomputing the
   32 original calibration scores, and **publishes `manifest.json` last**;
8. offers `--verify-only`: independently checks source archive bytes,
   exact original cohort IDs, model binary SHA-256, response cache SHA-256,
   normal-only calibration score vector/cutoff and source/builder provenance,
   **without deserializing joblib/pickle**.

It never alters frozen model selection, 2023 publisher data, original
research files or main Git branch. A failure leaves partial diagnostics
with NO accepted manifest. Every new successful candidate output directory
must be previously nonexistent.

## Simple Windows start — do not use old G5 directory

Download the
[`bootstrap_battery_brand3_from_any_folder.cmd`](../scripts/bootstrap_battery_brand3_from_any_folder.cmd)
raw source from this exact branch, and double-click. It safely clones the
new branch into **Documents/HealthCar_Battery_Brand3_PR35** (or an unused
numbered directory), calls the pinned PowerShell runner and never resets,
cleans, or changes the existing older HealthCar checkouts.

For a terminal already in this exact branch:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_brand3_only_windows.ps1
```

The new PowerShell command first runs the unchanged official v11
`-PreflightOnly`, provisioning an isolated exact Python **3.12** when
needed (never modifies a verified older G5 environment), verifies
frozen data/protocol/seed roles, runs the new source-only pytest file,
downloads only the 55 MB original brand3 archive and performs a one-profile
fit. It chooses a new numbered output folder and runs **separate**
`--verify-only` against the just-created model.

To only inspect the plan and execute tests without downloading or fitting:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_brand3_only_windows.ps1 -TestOnly
```

If the original `battery_brand3.tar.gz` is already present in a local
folder, reuse it (verified against publisher MD5) without downloading:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_brand3_only_windows.ps1 -ArchivesDir "$env:USERPROFILE\Documents\NC2023_original_archives"
```

Manual Python API (with pinned Python/requirements installed):

```shell
python scripts/fit_battery_v11_brand3_public_only.py --plan-only
python -m pytest -q tests/test_fit_battery_v11_brand3_public_only.py
python scripts/fit_battery_v11_brand3_public_only.py --raw-dir "/path/to/brand3-archives" --out "/path/to/unused-external-model-dir" --download-public-original
python scripts/fit_battery_v11_brand3_public_only.py --raw-dir "/path/to/brand3-archives" --out "/path/to/unused-external-model-dir" --verify-only
```

Regular pytest is offline and does not fit or download. An **opt-in actual
real 55 MB source integration test** is also included: set
`HEALTHCAR_BRAND3_TAR_DIR` to an authorized local folder with the exact
original publisher archive before running pytest. That test deliberately
mutates its own temp model binary afterward to prove tamper rejection.
Neither it nor any other test may be reported green without actually
running it on Python.

## Scientific boundary (mandatory)

- **This is ONE SOURCE-specific final-development research model, not full
  three-model canonical Battery v11 or new independent fault validation.**
- All 100 EVs were already known during the frozen experiment. Neither the
  original 9 fault labels nor the model's training/calibration outputs are a
  new field-event holdout.
- Frozen v11 original outer-development **brand3 recall was 66.67%**, below
  the >=70% acceptance gate; this new fit does not change that result.
- The canonical entire original-archive three-profile fit still needs
  brand1 and brand2 sources (the three files total ~1.48 GB).
- Independent external EVs with **confirmed ground-truth fault labels,
  disjointness and exactly compatible 128×8 signal semantics** are still
  unavailable; there is no scientific ROC/Recall/FPR PASS to claim.
- GitHub-hosted Actions jobs have been failing before any executed steps
  (Issue #18). The assistant's Python/container execution service returned
  ClientError, so these new tests/model have not actually run here.
  **Keep this PR in Draft.**
