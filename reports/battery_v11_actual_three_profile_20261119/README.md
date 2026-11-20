# Battery v11: actual three-profile development execution — 19 November 2026

The source-specific candidate workflow now executed successfully on Linux, Python 3.12.14, using the original publisher archives for brand1/brand3 and the original processed table for brand2. All 347 vehicles were previously exposed development vehicles. This closes the missing three-profile fitting checkpoint, not independent EV validation.

## Launch blockers repaired

- Restore the missing final blank line in `conditional_response_v10.py` from the existing `reference/v11/conditional_response_v10.as_run.py`. Its SHA256 is again the original frozen `c39a71f15a3948b2455dec63cb792f19664cecb7bd3b614e2f477e30c5eab1ed`. No protocol checksum or algorithm was changed.
- Correct copied brand3 expectations in the brand1 test: `combined__et`, 198 unique EVs.
- Exercise both source/model overlap and receipt location guards explicitly in the overlap test.

## Actually executed

| Profile | Development EVs | Fit EVs | Normal calibration EVs | Frozen method | Threshold |
|---|---:|---:|---:|---|---:|
| brand1 | 198 | 139 | 59 | combined__et | 0.3921525104787327 |
| brand2 | 49 | 37 | 12 | old__et | 0.6918072529263167 |
| brand3 | 100 | 68 | 32 | combined__logistic | 0.24913440856444635 |

brand1 extracted 476,739 clean snippets; brand3 extracted 29,598. Exact original file sizes and publisher MD5s were verified before extraction. Saved models were loaded inside their trusted fitting operation and all calibration scores were recomputed. The combined read-only verifier subsequently rehashed all models and source archives, created a triad receipt, and successfully verified that receipt again.

| Profile | Model SHA256 |
|---|---|
| brand1 | `9c9283dd96df40eb583416fbd71520217ba0c0f967ecafa1ceda6d468eb17998` |
| brand2 | `84e68a224c057d6bf757ce85b5a35a4185c99e0f6cf430bd33d7025b2e46e41b` |
| brand3 | `1e3778f0f1a049a66d4049723c7deec7e08c950e32715e39e1f5b59dbd706526` |

Original archive SHA256:
- brand1: `eed43833f20dc81f943512a639c2a1896f4000f1280972270807ec3b19adb0f6`
- brand3: `afb5fb2a762cceb5627c112ed2d8d981590274e7f44239321d64384e317b4fd0`

Brand2's 12 calibration scores and threshold exactly match the separately archived 15 November Python 3.13.5 execution. The joblib bytes differ because the current repository wrapper is different; byte equality to that old standalone artifact is not claimed.

## Verification

`106 passed, 1 skipped in 10.57s`. Tests covered the three source-specific builders, shared final-fit builder, triad verifier, Windows runner source checks, and original-source downloader. Environment variable `HEALTHCAR_BRAND3_TAR_DIR` enabled the actual original brand3 fit/tamper integration test. The optional duplicate brand1 full-training pytest was skipped; actual brand1 training and saved-model inference were executed separately via CLI.

Pinned numerical libraries: numpy 2.3.5, pandas 2.2.3, scipy 1.17.0, scikit-learn 1.8.0, joblib 1.5.3; pytest 9.0.2.

Source base: `e48db9ee90836712820e819466a3c21e051c0915`, plus the three fixes in this branch. Frozen source tables and selection evidence were checked before training. Models, response caches and execution logs are retained in the separate `HealthCar_Battery_V11_Three_Models_20261119.zip` evidence package, not in Git.

## Remaining gates

- Independent external EVs scored: **0**. No new held-out AUC, recall, FPR, or AP is claimed. Calibration alarm fractions are not external FPR.
- Battery EV validation: **OPEN**. Freeze these artifacts before acquiring a compatible, physically independent fault-labelled cohort and controls; do not use known EV fragments as new test vehicles.
- Canonical three-raw-archive runner: **NOT EXECUTED**. This source-specific route needs two raw archives because brand2 uses the frozen processed-only model.
- Native Windows PowerShell and hosted GitHub Actions: **NOT EXECUTED HERE**.
- Full G5 and G6 acceptance: **OPEN**.
