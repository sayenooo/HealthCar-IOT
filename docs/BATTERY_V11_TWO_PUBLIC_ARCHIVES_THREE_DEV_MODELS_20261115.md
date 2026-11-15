# HealthCar Battery v11 — Three source-specific models from TWO originals (research only)

**Date:** 2026-11-15 · **Status:** implemented on Draft PR #36, **not executed**
in a real Python runtime in this session.

## Why this workflow

The original immutable v11, 347 already-exposed NC2023 EV cohort selected:

| Source | Original source EVs | Original selected model | Model FIT EVs | Normal-only calibration EVs | Public raw archive required |
| --- | ---: | --- | ---: | ---: | --- |
| brand1 | 198 | `combined__et` | 139 | 59 | yes, 1,191,991,306 bytes |
| brand2 | 49 | `old__et` | 37 | 12 | **no**, original 324-feature CSV suffices |
| brand3 | 100 | `combined__logistic` | 68 | 32 | yes, 55,469,605 bytes |

The **exact same original frozen** `fit_profile()`, normal-only
`response_bundle()`, and `develop_profiles_v7.roles()/cut()` algorithms
are reused, one source at a time. No model choice, feature, seed or
threshold is reselected. All 347 original vehicles were previously exposed.

Compared with the original canonical builder's strict 3-public-tarball
preflight, the source-specific workflow needs **only 2** real originals,
because `old__et` never calls the brand2 raw-response extractor. Its total
original publisher download is **1,247,460,911 bytes** (~1.25 GB, ~1.16 GiB),
saving **236,920,600 bytes** of brand2 source download. **This is not a
canonical three-raw-archive attestation** and does not replace it.

Original official URLs (public, processed NC2023 original files, not
private underlying manufacturer recordings):
- brand3: https://ndownloader.figshare.com/files/41519169, exact original MD5
  `038e953f199bc86f356e03c88098df99`
- brand1: https://ndownloader.figshare.com/files/41520222, exact original MD5
  `8d32af34063c0475587c07f6021861a1`

## Single Windows execution (no assumptions about current CMD folder)

**Easiest:** download and double-click this PR branch's
`scripts/bootstrap_battery_three_source_from_any_folder.cmd` (GitHub
authenticated checkout required if the repository is private). It creates
an independent `Documents/HealthCar_Battery_ThreeSource_PR36` checkout;
it checks the origin, branch, clean tree and fast-forwards only. It never
`git reset --hard` or changes the previous `HealthCar_G5_fix_20261114`.

**Or** inside the exact PR #36 branch checkout, execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_three_source_windows.ps1
```

The launcher:
1. runs the existing full original **frozen v11 preflight**, checks the
   pinned Python **3.12**, exact NumPy/pandas/sklearn/SciPy/joblib and
   pytest versions, and source method/cohort plan for all three profiles;
2. performs local source-only and original brand2 **49-EV real frozen CSV**
   regression tests, including adversarial forged receipt cases;
3. creates an **unused** numbered Documents output root;
4. fits brand2 from exact SHA-pinned `old__et` 49-EV CSV only; verifies
   original 12-normal calibration and saved joblib SHA/score smoke;
5. downloads or safely resumes **only** original 55 MB brand3;
   verifies original exact size/MD5, fits and reattests its model;
6. downloads or resumes the original 1.19 GB brand1; again checks original
   exact size/MD5, fits and reattests its model;
7. calls the **independent byte-only** three-source
   `scripts/verify_battery_v11_three_source_development.py` verifier
   to reopen all source-specific receipts, models, response caches, seeded
   calibration IDs/threshold scores and original archives. It emits
   `triad_manifest.json` **only after all three independent checkers pass**;
8. immediately reopens the newly saved final receipt with `--verify-only`
   to reject any in-flight changes. No model is unpickled by the verifier.

**Only inspect frozen plans** (no models or bulk downloads):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_three_source_windows.ps1 -PreflightOnly
```

**Execute source tests including processed-only brand2 unit fitting** (but
do not download brand1/brand3 or write the final trio):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_three_source_windows.ps1 -TestOnly
```

**Reuse real existing publisher archives from an approved local folder:**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_three_source_windows.ps1 -ArchivesDir "$env:USERPROFILE\Documents\NC2023_original_archives"
```

The Windows runner uses a stable source directory
`Documents/HealthCar_NC2023_two_originals_brand1_brand3`. A new numbered
research directory (e.g. `HealthCar_battery_v11_three_source_dev_001`)
stores `brand1/`, `brand2/`, `brand3/` and the final
`triad_manifest.json`. A failed/interrupted run may leave **partial**
per-profile files; there is no final accepted trio receipt. The original
source downloads' `.part` files are safely reusable; outputs are never
overwritten or silently treated as PASS.

## Read-only verification API

For a completed three-source run, from the PR #36 checkout:

```powershell
python scripts\verify_battery_v11_three_source_development.py --brand1-out "$env:USERPROFILE\Documents\HealthCar_battery_v11_three_source_dev_001\brand1" --brand2-out "$env:USERPROFILE\Documents\HealthCar_battery_v11_three_source_dev_001\brand2" --brand3-out "$env:USERPROFILE\Documents\HealthCar_battery_v11_three_source_dev_001\brand3" --brand1-raw "$env:USERPROFILE\Documents\HealthCar_NC2023_two_originals_brand1_brand3" --brand3-raw "$env:USERPROFILE\Documents\HealthCar_NC2023_two_originals_brand1_brand3" --receipt "$env:USERPROFILE\Documents\HealthCar_battery_v11_three_source_dev_001\triad_manifest.json" --verify-only
```

Use the exact pinned Python3.12 executable selected by the original launcher
rather than an arbitrary `python` command when possible. The explicit
paths above are **illustrative** only; the selected numbered output may differ.

The verification checks actual source/model bytes, not merely the presence of
a JSON `"status":"passed"` field. The trio receipt stores **only hashes and
source-scoped counts**, no vehicle IDs, raw telemetry or fitted binaries.
Its exact scientific flags remain `battery_ev_validation_passed=false`,
`canonical_three_archive_fit_executed=false`,
`independent_physical_ev_fault_validation=false`,
`external_fault_evs_scored=0`,
`g5_full_acceptance=false`, `g6_independent_ev_acceptance=false`.

## Evidence honesty / remaining blockers

At publication, the assistant-side Python and container runtimes returned
`ClientError`; hosted GitHub Actions ran zero test/checkout steps because
of an unresolved external CI dispatch blocker (Issue #18). Thus the new
three-source coordinator has **not** been run, and no actual three
trained-model artifacts or independent scientific EV PASS have been produced.
The added synthetic, negative-control test suite is **committed but not
pytest-executed**. Static GitHub source assertions are not executable
tests. This PR stays **Draft**.

The main canonical 3-archive fit remains its own stricter published-source
milestone. Independent EV Battery scientific validation additionally needs
a disjoint, physically fault-adjudicated EV cohort with compatible original
128x8 sensor semantics, and all preregistered per-vehicle metrics. G5/G6
physical EV end-to-end acceptance is a separate unresolved milestone.

> Original outer-development recall: brand1 70.00%, brand2 56.25%,
> brand3 66.67%. Repeated tests on any of those disclosed development EVs
> **cannot** turn the scientific EV Validation gate green.


## 15 November repair: resumable stage-specific saved-model replay (code available; Windows not executed here)

The three-source Windows runner now accepts **`-ResumeRoot`**, explicitly
pointing at one prior `Documents/HealthCar_battery_v11_three_source_dev_NNN`
directory created by this very runner. The new recovery workflow exists
because a 1.19-GB brand1 download could fail *after* successfully finishing
brand2 and brand3. Starting from scratch in a fresh output directory
would retrain both already verified profiles needlessly.

Example (replace `001` with the **actual prior folder**):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_three_source_windows.ps1 -ResumeRoot "$env:USERPROFILE\Documents\HealthCar_battery_v11_three_source_dev_001"
```

Fail-closed behavior:
1. Only an existing, non-reparse/symlink **three-source numbered directory
   directly under Documents** can be resumed; arbitrary paths are refused.
2. Every prior profile having `manifest.json` is **verified via its
   original source-specific `--verify-only`** before reuse. A forged
   complete manifest blocks the run; no over-writing or silent retraining.
3. A source-profile directory left incomplete by an interrupted Python fit
   is **preserved untouched**. The next free
   `brand1_retry_001`, `brand2_retry_001` etc. is used instead.
4. More than one complete manifest for the same source is considered
   ambiguous and refused.
5. The original Figshare `.part` files are resumed only by the original
   downloader with exact HTTP Range/size/MD5 safeguards.
6. If a complete final `triad_manifest.json` already exists, the runner
   runs the **entire read-only three-source byte reattestation** and does
   not replace the receipt.
7. The original non-resume run still creates a fresh uniquely numbered
   folder and never mutates existing G5/older Battery directories.

**Evidence distinction:** the PowerShell runner and source-contract
regression tests were reviewed in GitHub. They were **not executed on a
Windows PowerShell 5.1/3.12 host** in this assistant session. Source
guardrails do not establish actual successful interrupted-download
recovery until a controlled Windows test completes. The resumed model
artifacts remain already-exposed research development models, not
independent physical EV failure validation.
