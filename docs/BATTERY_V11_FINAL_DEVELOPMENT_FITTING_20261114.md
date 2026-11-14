# Battery v11 — deterministic final-development fitting candidate

**Protocol fixed 14 Nov 2026. Not independently EV validated. No deployment.**

This adds a complete fit-and-normal-calibration **research candidate builder**,
not a retrospective claim that new vehicles have been correctly diagnosed.
It is stacked on PR #31 and does not alter original v11 scripts, frozen source
tables, G5/G6 research runner or `main`.

## Method-selection input and result

Frozen development `20261105_feature_augmentation_v11/selection.csv`
contains 60 previously inner-selected choices
(3 profiles × 5 outer folds × 4 policies). The builder uses **only**
five `policy=all` inner winners per profile, counting the most frequent
choice. A frequency tie is broken lexicographically; no
`outer_selected.csv`, `outer_all.csv`, outer recall, external labels or
test scores are used in this new selection step.

The resulting selection from the actual GitHub saved 60-row CSV is:

| NC2023 development profile | Frozen-choice plurality | Votes among five |
| --- | --- | --- |
| brand1 | `combined__et` | 2/5 (other choices: old__et 1, response__et 1, response__logistic 1) |
| brand2 | `old__et` | 2/5 (others: old__logistic 1, combined__et 1, response__et 1) |
| brand3 | `combined__logistic` | 2/5 (others: old__et 1, combined__et 1, old__logistic 1) |

**This is a newly specified development-stage rule**, based on an already
disclosed original cohort and historic inner decisions, **not** a protocol
that was preregistered before the Nov 5 v11 development results.
It cannot independently validate prediction quality. The original
primary development failures remain unchanged: brand2/brand3 recall
below 70%. A *new external* preregistration is still mandatory.

## What the builder actually does

`scripts/fit_battery_v11_final_development.py`:

1. Re-hashes **all original v11 frozen code/data** from the original
   `feature_augmentation_v11_freeze.json`, plus the original selection
   CSV and summary against `EVIDENCE_SHA256.json`. It checks the
   original status remains development-only and 347 EVs exposed.
2. Before writing any output, verifies that the **three original NC2023
   compressed archives** have correct exact sizes and publisher-linked
   MD5 from the frozen source-audit metadata; also computes SHA-256 of
   the original archives for the research record. No new download.
3. Separates calibration from fit for **each source profile** using
   the unmodified `develop_profiles_v7.roles` routine with newly frozen
   `seed = 20261114 + profile index`; only normal EVs go to
   calibration, not the supervised model fit or response model.
4. Uses the original v11 estimator families, ordered 324 features and
   old/response/combined choices. Response views refit
   **StandardScaler + Ridge(alpha=10)** on **normal training EVs only**,
   weighting each EV equally. The generated 12 residual statistics are
   compared numerically to the original v11 function before acceptance.
   No fit or scaler sees calibration EVs.
5. Trains one **profile-scoped candidate** for each of the three
   original development profiles. Computes the original finite-sample
   normal-only 90th-percentile threshold, stores exact model/scaler/
   response model, feature order, threshold and strict-greater-than
   decision in a new `joblib` bundle.
6. Rejects an output directory inside the Git repository or nested within the original archive tree; large joblib/cache files stay outside both trees. Records source SHA-256, **the exact fitting script SHA-256**, chosen methods/counts, frozen protocol SHA,
   dependency versions, input dimensions, calibration-score SHA-256
   and bundle SHA-256. Creates `manifest.json` **last**, only after
   all three candidate bundles finish. Refuses overwrite.

`joblib` is Python pickle-based: load **only files produced by a trusted
local build**, never untrusted downloaded binaries. Raw private archive
sources and intermediate cache must **not be committed to GitHub**.

## Usage on the machine with original private NC2023 archives

Safe plan (checks frozen v11 sources and saved decisions, **no model fitting**):

```cmd
python scripts/fit_battery_v11_final_development.py --plan-only
```

Actual new fit (requires all three original private
`battery_brand*.tar.gz` archives and compatible pinned Python environment):

```cmd
python scripts/fit_battery_v11_final_development.py --raw-dir "%USERPROFILE%\Documents\NC2023_original_archives" --out "%USERPROFILE%\Documents\HealthCar_battery_v11_final_candidate_001"
```

The source directory above is an **example**; use the actual existing
private original-archive directory. No files were downloaded or model
training executed by the current GitHub connection. A successful local
fit would return
`FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED` with three
immutable model bundle hashes; it would **not** return Battery EV PASS.

**Test:** `python -m pytest -q tests/test_fit_battery_v11_final_development.py`
runs synthetic guardrails without private archives. In particular it tests
unmodified response-transform numerical parity, model-choice tie-breaks,
normal-calibration disjointness, binary-only labels, SHA binding and
no-overwrite behavior. These tests need a Python environment with
numpy, pandas, scikit-learn, joblib and SciPy.

## Unresolved before any external score

- **No confirmed new independent EV** with compatible live 128×8 channel
  semantics, identity mapping and adjudicated fault/control truth.
- A profile label like `brand1`, `brand2` or `brand3` from NC2023
  is not a general EV make/chemistry classifier. This builder makes
  **three development-profile candidates**, not a universal model.
  A new dataset requires a legitimate target-domain/profile protocol;
  never route EVs by their ground-truth fault labels.
- The original v11 development data have already been repeatedly
  inspected; the new selection is scientific development, not a new
  blinded holdout and not evidence that the 70% recall gate is met.
- The bundles have no certified independent scoring API or verified
  external feature mapping. Building artifacts is **not** a valid
  independent EV Validation PASS, G5 full acceptance or G6 full acceptance.

**Do not merge this experimental stack into main or relabel legacy
2026-10-22 brand3 `model.joblib` as v11.** Preserve all saved failure
reports and original development experiment results.

## Read-only post-fit artifact verification

The fit step creates up to three `*_development_candidate.joblib` files,
a source cache, and **last**, only on full completion, `manifest.json`.
An interrupted/failed fit may leave partial files; never consume a directory
without a successful independent reattestation.

`scripts/verify_battery_v11_final_candidate.py` checks the saved
`manifest.json` against frozen in-repository protocol and original inner
choices, re-hashes **every candidate model binary**, confirms per-profile
method, threshold, fit/calibration counts, training provenance and
absence of external-validation claims. **It does not deserialize joblib.**

For an existing output directory (example Windows CMD):

```cmd
python scripts/verify_battery_v11_final_candidate.py --out "%USERPROFILE%\Documents\HealthCar_battery_v11_final_candidate_001"
```

For the stronger confirmation that also re-hashes the three original archives:

```cmd
python scripts/verify_battery_v11_final_candidate.py --out "%USERPROFILE%\Documents\HealthCar_battery_v11_final_candidate_001" --raw-dir "%USERPROFILE%\Documents\NC2023_original_archives"
```

A clean reattestation reports
`READ_ONLY_CANDIDATE_BYTES_REATTESTED_NOT_EXTERNAL_VALIDATION`.
It is **not** a battery EV scientific PASS. It proves saved artifact
integrity but not correct predictions, external mapping, fault timing,
production readiness or universal profile generalization.

The additional adversarial test module
`tests/test_verify_battery_v11_final_candidate.py` covers interrupted
runs, changed model bytes, altered selection, forged acceptance flags,
invalid thresholds and symlinked models.

**Execution status as of this GitHub revision:** The new train/verify
scripts and tests are committed but the full original-source fit and the
new `pytest` modules have not been executed in this connected GitHub
session; the repository's hosted Actions jobs still do not allocate
runners. No original model binaries or final candidate manifest have
been generated by this session.

## Guarded Windows 3.12 launcher (PR #33)

Rather than manually guessing five commands, the new
`scripts/run_battery_v11_final_windows.ps1` performs, **in this order**:

1. Pinned existing Python 3.12 environment/package-import checks.
2. Read-only v11 freeze/selection `--plan-only`.
3. Both fit and read-only receipt source-only pytest modules.
4. Finds the **three separate NC2023 `battery_brand1/2/3.tar.gz` files**
   in known Documents/Downloads locations (never substitutes G5 package ZIPs).
5. Picks a new unused, external-to-Git Documents output folder; the Python
   fit verifies all original archive sizes and MD5 and records SHA256
   **before allocating it**.
6. Trains three source-scoped development candidates; requires a completed
   manifest and then re-hashes all model binaries and all three source
   archives through the independent read-only verifier.

To run just the safe no-model preflight from Windows PowerShell **after checking out
PR #33**:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -PreflightOnly
```

To run source-only tests after frozen preflight, without source models:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -TestOnly
```

To request an actual new fit if the original private archives are already
present in one of the bounded locations (or specify their exact location):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -ArchivesDir "C:\Users\sayen\Documents\NC2023_original_archives"
```

The last path is **illustrative, not a verified location**. The launcher
fails closed if archives, tests or dependencies are missing. A failure may
leave partial, unaccepted files in a new numbered output directory; never
reuse that directory. This launcher does **not** install Python, download
private source data, sync anything to GitHub, or authorize scientific EV PASS.

**Execution environment limitation:** The tool-connected machine cannot
execute commands on the user's local Windows PC. The new Python and Windows
launchers have been authored in this Draft PR; no CI/Windows training PASS
is claimed from that alone.


## Additional integrity guard

The fitted candidate `manifest.json` records
`builder_script_sha256` for the exact file
`scripts/fit_battery_v11_final_development.py`.
The independent verifier rejects a candidate if the fitting script no
longer matches its recorded bytes, even if the model binaries and original
selection rows are unchanged. The adversarial verifier tests include a
post-fit builder-script modification.

The Windows launcher chooses its numbered output directory **outside**
the source directory even when the three NC2023 tarballs happen to be
stored directly in Windows `Documents`.

**Verification caveat:** GitHub commit/source inspection is not a local
Windows run or pytest result. The original NC2023 archives and the user's
Windows interpreter have not been accessible to this session; no fit or
source-only pytest PASS is claimed for this latest PR revision.

## Local focused Python smoke and duplicate-identity bug fix (14 November)

A manual, source-matched reconstruction of the **`choose_methods`** and
**`response_bundle`** functions from this branch and the **source-CSV
membership validation block** from the read-only verifier was tested
with local Python 3.13, NumPy 2.3.5, sklearn 1.8.0, pytest 9.0.2:

- **27/27 focused tests PASS** on synthetic fixtures. Checks cover exact
  response-feature numerical parity over four seeded synthetic trials,
  invalid choice schemas/duplicates, absent response snippets,
  model fit/calibration disjointness, positive-label calibration leakage,
  forged vehicle IDs and counts, changed original feature hashes and
  duplicated source EV rows.
- The original 60-row v11 `selection.csv` was reconstructed independently
  from the live GitHub file; local SHA-256 **`660588f1f1fd9c029a3d1de082480298a2350c3c2afb1a11b36ccd47e21692a0`**
  matches the original experiment `EVIDENCE_SHA256.json` exactly.
  Running the reconstructed `choose_methods` returned brand1
  `combined__et`, brand2 `old__et`, brand3 `combined__logistic`.
- **Bug actually found during focused tests:** the first implementation
  converted vehicle rows to a dict without verifying the row count; a
  duplicated source EV ID could silently overwrite an earlier row.
  The verifier now checks both total rows and unique identities against
  the original profile count. Added a regression test where a duplicate
  is introduced, row count preserved, and hash metadata recomputed.

**Scope:** These are executable local tests of *extracted matching
functions and verifier blocks*, not an execution of the whole GitHub
PR #33 pytest modules or the Windows script. Original three ~GB-scale
NC2023 archives were not on this connected computer or the user's Drive
search, so no real final fit, no full pipeline comparison, no model
serialized from original sources and no independent physical EV
validation can be claimed. Python 3.13/scikit-learn 1.8 is not the
intended pinned Windows Python 3.12 environment. CI runner assignment
remains unavailable. Preserve Draft and all external acceptance flags
as false.

## Consolidated local regression run

Retested the *previous independently reproduced full final-freeze attestor*
(Git blob of local `audit_battery_final_freeze.py`:
`553b66bda3af66274a3d2c5f0b5f6b02f9e16fdc`)
together with the two **focused extracted-function suites** for this PR
(algorithm parity + vehicle role identity). Command from isolated local
Python test directory:

```text
python -m pytest -q healthcar_final_freeze_audit/test_audit_battery_final_freeze.py test_healthcar_choice_parity.py test_healthcar_membership_smoke.py
.........................................                                [100%]
41 passed in 0.98s
```

The 41 tests include 14 complete **prior** freeze-auditor tests, 12
selection/response-function tests and 15 vehicle-membership tests.
The frozen original 60-row `selection.csv` SHA was verified against
the historical experiment receipt before this rerun. **Do not confuse
these 41 local cases with tests of the full new training script,
the complete updated verifier module, Windows launcher or the
unavailable private NC2023 original archives.**


## New scoring contract and local test evidence

A pure source-profile research-scoring interface is now committed as
`scripts/score_battery_v11_candidate.py`. It reconstructs the exact
v10 9-dimensional response design and frozen-v11 12-value residual
aggregation, validates raw `(N,128,8)` sensor order/time/extrema and
original 324-feature mapping, and explicitly refuses to label its
output as a probability of physical EV failure. It does not deserialize
model files, re-fit transformers, select source profiles automatically
or assert external-feature provenance.

The fit bundle now also includes the explicit source profile and a
separate original 324-feature-name list, required by the scorer; no
original source data, prior experiment, or `main` change.

**Real locally executed scoring tests:** 33/33 PASS, including three
trusted local joblib round-trip score-preservation tests. The
committed source/test Git blobs were checked against the exact
locally executed bytes. See
`docs/BATTERY_V11_RESEARCH_SCORING_CONTRACT_20261114.md`
for both SHA-1 blob identities and the strict scientific limitations.

The Windows `-TestOnly` wrapper now includes this third test module
in addition to fit and source-receipt tests. Full Windows tests and
original three-archive fitting are still **not executed** here.

## Frozen 324-feature extraction and end-to-end research scorer

The missing old-feature source stage is now implemented as a separate
pure function in `scripts/score_battery_v11_candidate.py`. It recreates
the original NC2023 per-snippet 9-signal × 12-statistic array and three
vehicle-level pooling modes (median/IQR/q90) to produce **exactly
324 frozen named predictors** from QC-valid raw `(N,128,8)` snippets.
For more than 256 snippets it requires unique original member names
to reproduce the original SHA256-lowest-256 selection, and refuses
an unnamed large history.

`score_source_vehicle_from_raw` connects this source-derived old
feature mapping with old/response/combined source models without
labels or retraining. The model's explicitly saved source profile
and strict normal-only threshold are reused.

**Actual local test run:** `53 passed in 1.49s` on the new 20
differential/three-mode end-to-end cases plus 33 prior scorer tests.
The exact Git blobs of the executed three code/test files are
documented in
`docs/BATTERY_V11_RESEARCH_SCORING_CONTRACT_20261114.md`.

The Windows `-TestOnly` wrapper includes both test files now.
**This is synthetic algorithm correctness, not a real new EV
validation pass.** No original three NC2023 archive download,
training on private raw sources, or physical-EV external result
has been produced in this runtime; retain Draft and scientific
acceptance false.

## Public original-archive discovery and guarded download

**Important correction:** The NC2023 original three source archives are
public Figshare files, **not inherently private user archives**.
Their publisher download URLs, IDs, sizes and MD5 checksums appear in
the original frozen `data/source_audit/fault_metadata.json`, whose
SHA256 is pinned in the v11 protocol. See
`docs/BATTERY_NC2023_PUBLIC_ARCHIVES_DOWNLOAD_20261114.md`
for exact source identification and safety boundaries.

A new opt-in streaming downloader
`scripts/fetch_battery_nc2023_originals.py` verifies pinned metadata,
does not overwrite existing originals, writes only fresh `.part`
files and atomically promotes **only exact size+MD5 matching archives**.
It never uploads datasets or changes original experiments.

**Offline verification:** 10/10 new downloader tests passed.
Combined exact-blob local test run:
`63 passed in 1.39s` (10 downloader + 20 frozen 324-feature extractor
+ 33 scorer tests). No real Figshare archive download occurred in
this container: the hosted Figshare page returned HTTP 403 and
local DNS was unavailable. **No original NC2023 fit or true
independent physical EV validation** was run.

The new explicit Windows command (when running the PR branch locally
with network and enough free disk space) is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -DownloadPublicOriginals
```

The command first checks pinned Python and original v11 evidence and
runs all new test modules, then downloads the exact three original
archives, fits three *development-only* candidate models, and runs
the read-only model/source-byte attestor. A successful local run
still **does not meet independent Battery EV acceptance**.

## 15 Nov: post-fit executable-binary check, after byte-only reattestation

A successful candidate receipt verifies only the original source
cohort/hashes and saved-model **bytes**. It intentionally does not
establish the artifact can deserialize and calculate valid scores.

The Windows runner now additionally requires
`scripts/smoke_battery_v11_saved_candidates.py
--out <new-model-output> --allow-trusted-local-joblib`
**only after** the independent read-only SHA attestor succeeded.
This optional trusted-local tool is not an alternative to the
non-unpickling receipt attestor and must never be run on untrusted
downloaded joblib files.

The smoke loads locally generated trusted models, reconstructs
the original frozen old and/or normal-only response features,
and checks positive-class scores for one **training** and one
**normal-only calibration** EV per profile, six known EVs in
total. No external labels, threshold retuning or previously unseen
vehicles are used. The new non-overwriting output file is
`postfit_scoring_smoke.json` and explicitly records
`physical_ev_fault_validation_passed=false`.

**Executed offline synthetic test evidence:** 7/7 new post-fit
checks and 84/84 combined local source regression tests PASS,
against locally executed Git blob-identical source and tests.
All-new-scoped documentation:
`docs/BATTERY_V11_POSTFIT_MODEL_EXECUTION_SMOKE_20261115.md`.

**Important:** original three NC2023 source archives were not
fetched in the assistant's environment, thus no genuine new
trained candidates or Windows end-to-end smoke receipt exists
yet. GitHub Actions cannot substitute for local original-source
execution while jobs fail before getting a runner.

## 2026-11-15: actionable, privacy-aware error receipts (CLI)

A practical blocker in the user's repeated Windows attempts was that
the source fitter, independent SHA verifier and post-fit smoke printed
only `BLOCKED` / `FAILED_CLOSED` plus an exception class. This
prevented distinguishing a missing original source archive,
frozen-input mismatch, incorrect development split, altered response
cache or saved-model execution failure.

The three Python CLIs now include a **bounded `reason` field**,
but only for **their own, explicitly curated exception classes**:

- fitter: `FinalFitError`;
- independent, no-joblib verifier: `CandidateError`;
- trusted-local saved-model smoke: `SmokeError`.

CR/LF are stripped from the curated reason and the output is capped
at 240 characters. Unknown errors from pandas, scikit-learn,
filesystems or pickle/joblib receive **`reason: null`**, rather than
echoing a potentially private path, source row or vehicle ID. All
failure statuses and non-PASS scientific flags remain unchanged.

Added six new regression tests: a safe, actionable protocol failure
and an unknown-library error with a private sentinel for each of
the three CLIs. They are committed in
`tests/test_fit_battery_v11_final_development.py`,
`tests/test_verify_battery_v11_final_candidate.py` and
`tests/test_smoke_battery_v11_saved_candidates.py`.

**Actual local execution evidence:** pre-existing offline suites
for downloader, source scorer, bootstrap, saved-model synthetic
smoke and Cao GIS zip inventory were re-run:
**93/93 PASS** on Python 3.13.5 (2.11 s).
The **six new CLI regression tests, fit/verify suite and user's
pinned Windows Python 3.12 runner have NOT been executed** in
this runtime, so they are not counted as passed.

The GitHub Actions job remains a distinct infrastructure block.
Earlier explicit retry of run 43619042367 attempt 2 again returned
no assigned runner and zero steps; GitHub job logs returned
BlobNotFound. Code correctness cannot be inferred from that failure.
Do not claim original NC2023 development fitting or independent
EV validation succeeded.
