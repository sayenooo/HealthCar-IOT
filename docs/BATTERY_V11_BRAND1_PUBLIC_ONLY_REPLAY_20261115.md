# HealthCar Battery v11 — original 1.19 GB brand1, one-source research fit

**Draft — 15 November 2026.** This is ONE development-only NC2023
source-specific model, not three-profile canonical final fitting,
independent physical EV validation, G5/G6 acceptance or production.

## Why this closes the *code path* gap, not the scientific gate

The frozen original 60-choice inner-selection protocol chooses **brand1
`combined__et`**, which needs its original publisher archive for its
12 conditional-response features. Brand2 `old__et` can be fitted from its
already-frozen CSV alone in [Draft PR #34](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/34).
Brand3's original 55 MB single-source candidate is separately prepared in
[Draft PR #35](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/pull/35).
This stacked branch adds the original brand1 one-source execution path, while
reusing the existing frozen `fit_profile`, `response_bundle`, `roles`,
`cut` and archive downloader unchanged.

### Exact published and frozen source identity

| Binding | Fixed value |
| --- | --- |
| Source | `battery_brand1.tar.gz` |
| Original author Figshare file ID | `41520222` |
| Original direct URL | https://ndownloader.figshare.com/files/41520222 |
| Published size | **1,191,991,306 bytes** |
| Published MD5 | `8d32af34063c0475587c07f6021861a1` |
| Frozen processed 198-car CSV SHA256 | `116e253a9da82722184d2dfe4218c0f2f3ff099fde5086d678f70f5f2051b31c` |
| Frozen feature-name order SHA256 | `2bb1480021026a8be7fec9dabbc8943ea458e8f38591f8edbaf3049c7c819cf2` |
| Frozen 60-choice selection SHA256 | `660588f1f1fd9c029a3d1de082480298a2350c3c2afb1a11b36ccd47e21692a0` |
| Frozen normal calibration-car ID SHA256 | `446252799438b54a41cc4d6153d83699eb10d121f89cc44c192deeb9b418cdd3` |

The original source has **198 already-exposed EVs** (168 normal, 30
fault-labelled). Unmodified `roles(frame, 20261114)` assigns **139 fit EVs
(109 normal / 30 fault-labelled)** and **59 normal-only calibration EVs**.
The model uses 324 existing processed features plus 12 same-source
normal-response features, unchanged frozen `ExtraTreesClassifier` at
300 trees/leaf2/max_features=.5/balanced/seed20261105, and strict
`score > cut(normal_only_scores)` on the original 59-EV calibration.

No external EVs are used or scored. The known outer-development experiment
is not an independent holdout: there were **0 fresh external labelled EVs**.

## Safety and saved evidence

- The initial preflight validates the exact original 347-EV protocol and
  selected brand1 source/feature/choice/freeze hashes before any fitting.
- Download requests only the exact publisher brand1 file. Original size and
  MD5 must match before a model output directory is created; corrupted
  downloads stay partial and cannot be consumed. The downloader resumes
  through exact HTTP Range and checks disk space.
- `scripts/fit_battery_v11_brand1_public_only.py` invokes the **unchanged**
  original PR #33 `fit_profile("brand1", ...)` and source-scoped response
  transformation. No outer-label parameter tuning or optimizer substitution.
- The output folder is new and located outside the repo/source archives,
  with trained joblib, original response NPZ/metadata, and the final
  `manifest.json` written only AFTER trusted-local model score replay.
- Read-only `--verify-only` checks frozen IDs, 59-score vector SHA256,
  percentile cutoff, publisher archive MD5, code source hashes,
  response-cache files, and trained model file hash **without unpickling**.
- Failures leave diagnostics but no successful manifest. The old G5 checkout,
  original experiments, `main` and branch PR #35 are unchanged.

## Windows reproducibility

From anywhere, download and run the versioned branch launcher
`scripts/bootstrap_battery_brand1_from_any_folder.cmd` from THIS PR.
It clones branch
`research/battery-v11-brand1-public-single-source-20261115` into a new
`Documents/HealthCar_Battery_Brand1_PR36` checkout (or numbered sibling).
The pinned Windows Python3.12 environment is reused **read-only** if
valid, otherwise the existing original Battery 3.12 setup is used.

Alternatively, from the exact PR branch root in Windows PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_brand1_only_windows.ps1
```

Source-only preflight and unit tests, no download or model:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_brand1_only_windows.ps1 -TestOnly
```

If the original archive is already present in a verified local folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_brand1_only_windows.ps1 -ArchivesDir "$env:USERPROFILE\Documents\NC2023_original_archives"
```

**Important:** This archive is approximately **1.19 GB** and the Python
pipeline also needs substantial local space for extracted/raw snippets
and cached arrays. Original Python3.12 and dependencies are required.
An interrupted download can be resumed without overwriting verified
complete originals. Do not run this against the older G5 fix folder.

## Tests and limitations

`tests/test_fit_battery_v11_brand1_public_only.py` includes:
original frozen method/roles, original publisher metadata, no-write plan,
refusal to overwrite, refusal to fit into Git, no successful manifest on
injected failure, false scientific PASS rejection, calibration hash
sensitivity and opt-in **real original archive** fit + model-byte tamper.
The actual 1.19 GB end-to-end test runs only if environment variable
`HEALTHCAR_BRAND1_TAR_DIR` points to an authorized original archive tree.

**As of 15 Nov 2026 the local Python/container execution service returned
ClientError. This newly committed brand1 code has NOT passed a real
Python3.12 pytest, raw archive MD5 check, end-to-end fit, source NPZ
generation, or saved model verifier. GitHub Actions jobs still fail before
runner step execution. Code review and committed static checks are not
an execution receipt.** Keep this PR **Draft** until an actual run.

Original frozen brand1 recall was exactly 70% in the old development
experiment, but brand2/brand3 remained below the required >=70% and no
external independent physical EV fault labels have been scored. Thus
full Battery EV validation, three-profile canonical fitting and G5/G6
acceptance all remain **OPEN**.