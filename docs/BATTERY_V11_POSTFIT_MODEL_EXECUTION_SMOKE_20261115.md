# Battery v11: trusted-local post-fit model execution smoke (2026-11-15)

## Scope and important limitation

This is a **separate, opt-in, post-fit runtime check** for three
source-specific **development-only** NC2023 models. It checks that a
saved model which has just passed the independent SHA256 byte auditor
can actually deserialize and produce a finite, two-class anomaly
score for *already disclosed* training and normal-only calibration
vehicles. It does NOT evaluate new EVs or independently validate
physical failures, forecast failure dates, perform fleet auto-routing,
or confer production approval.

The existing independent
`scripts/verify_battery_v11_final_candidate.py` remains **read-only
and never unpickles or executes joblib**.

## Trust boundary and order

`scripts/smoke_battery_v11_saved_candidates.py` must receive the
explicit `--allow-trusted-local-joblib` option. **Only use this for
model binaries produced in the same controlled local fitting run.**
Joblib/pickle deserialization can execute arbitrary code; a matching
manifest hash of downloaded/unknown binaries is not sufficient
to make those files trusted.

The workflow follows this fixed order:

1. Original v11 inner-selection/protocol preflight and pinned
   Python 3.12 dependencies.
2. Source-only local tests, original archive size/MD5 checks and
   fitting of three *development-only* candidate files.
3. Independent **no-unpickle SHA256 source/model attestation**,
   verifying model hashes, frozen inner choices, class memberships
   and normal-only calibration.
4. **Only if step 3 succeeds**, opt-in deserialization of locally
   produced candidates and six deterministic execution probes:
   first FIT EV and first normal calibration EV in each of the
   brand1, brand2, brand3 source profiles.
5. A separate `postfit_scoring_smoke.json` receipt is written
   without overwriting the frozen `manifest.json` or historical
   research experiments. An existing smoke receipt is not replaced.

For `old` models, the probe uses the original ordered 324
frozen-feature columns. For `response` and `combined`, it reuses
the cached raw-source v10 `X/Y/car` arrays, re-verifies their NPZ
SHA256 against the extraction receipt, and applies the **saved**
normal-only StandardScaler/Ridge/residual scales. No fit,
calibration or threshold selection occurs at smoke time.

The model is checked for the original source profile, method,
324-feature order (or 12/336 combined), classes `[0,1]`, normal
calibration threshold equality, finite probability outputs and
strict `>` warning decision. It refuses damaged cached response
arrays and mismatching saved-bundle metadata.

The receipt status is always
`THREE_TRUSTED_LOCAL_SAVED_CANDIDATES_EXECUTED_DEVELOPMENT_ONLY`,
with `physical_ev_fault_validation_passed=false`,
`independent_evs_scored=0` and `g5_g6_acceptance=false`.
It does not report recall/AUC on in-sample probes.

## Local executed test evidence

`tests/test_smoke_battery_v11_saved_candidates.py` contains 7
synthetic saved-model tests: old/response/combined scoring, all
six known-cohort probes, byte-verifier-before-joblib ordering,
explicit trust opt-in, receipt no-overwrite, damaged source
cache refusal, mismatched method rejection, and frozen response
formula parity. The synthetic verifier is mocked **only within
the scope of the smoke module import**: it cannot replace the
real verifier or scorer in other pytest files.

Executed locally on Python 3.13.5:

```text
python -m pytest -q healthcar_battery_scoring_replica/tests \
    healthcar_bootstrap_test/tests \
    healthcar_smoke_replica/tests/test_smoke_battery_v11_saved_candidates.py
84 passed in 2.01s
```

This combined set includes the previous 77 source-level tests and
seven new synthetic post-fit checks. The *exact* GitHub source/test
blob SHA-1s matched the files executed locally:

- `scripts/smoke_battery_v11_saved_candidates.py`:
  `2754f272226c107f7f223102a0d9059526c8453b`
- `tests/test_smoke_battery_v11_saved_candidates.py`:
  `155929b1c3d79af90131c4296a582115faf2978a`

This does **not** constitute an execution of the entire full PR #33
test suite in pinned Windows Python 3.12, a successful GitHub Actions
job, or a run with the genuine 1.5GB NC2023 archives.

## Windows automatic integration

The existing
`scripts/run_battery_v11_final_windows.ps1 -DownloadPublicOriginals`
automatically launches this smoke **after** the read-only candidate
verifier succeeds. `-TestOnly` runs the seven additional synthetic
tests without fetching archives or loading real model binaries.

The user's previous `HealthCar_Battery_AUTO_FIX.cmd` bootstrap
clones the current named PR branch in a new directory; it therefore
picks up this updated pipeline without changing the historical G5
checkout.

**Still OPEN:** original archive download and training on the
user's Windows machine; real saved-profile model execution on
these original sources; fresh incident-labeled independent EV
Battery Validation; full G5/G6 acceptance.

## 15 November: intermediate response-cache integrity gap closed

The first post-fit smoke checked each `brand*.npz` SHA256 against
`brand*.json`, but **those two cache artifacts were not bound to the
candidate's final manifest**. A malicious or accidental simultaneous
edit to the cache and its JSON could previously change the inputs
while leaving the saved model hashes and manifest unchanged.

**Both files are now bound to each candidate's immutable fit receipt:**

- For `response__*` and `combined__*` development models,
  `fit_battery_v11_final_development.py` records
  `response_cache_sha256` (NPZ) and
  `response_cache_metadata_sha256` (JSON) in that candidate's
  manifest record. For `old__*` models, both fields are `null`
  because those models do not use or create response cache data.
- The independent read-only verifier must confirm both digests
  before it reports saved candidates trusted for local execution.
  It additionally checks that the metadata's declared source
  profile matches the candidate, its cache SHA256 matches the
  pinned NPZ, its extractor source SHA256 equals the **original
  frozen v10** `conditional_response_v10.py` digest, and its
  original archive SHA256 equals the separately verified raw-source
  receipt. Symlinks or missing files fail closed.
- This strengthens reproducibility against accidental replacement
  of a cache after fitting. It is **not** a digital signature:
  a malicious party able to rewrite the entire manifest and all
  trusted originals is outside this local-integrity model.
- The existing post-fit smoke automatically invokes this
  read-only verifier **before** `joblib.load`; no separate
  user action or new CLI flag is required.

Added adversarial source-cache verifier cases for tampered/missing
NPZ/JSON, absent hashes, mismatched original archive, extractor
or source identity, plus a fit-side test for both response
hashes and a test proving old-only methods do not claim a cache.
These tests are now committed to PR #33. They do not establish a
full Windows/CI PASS or an independently held-out EV result.

No original v10/v11 source scripts or historical artifacts were
modified, and all acceptance claims remain DEVELOPMENT ONLY.

## 2026-11-15: reproducible normal-only calibration proof (post-fit)

The initial post-fit smoke merely tried two known development EV
predictions per profile. It **did not verify that the reported
anomaly threshold originated from the saved normal-only calibration
scores**. Worse, asking freshly recomputed `predict_proba` values
to match the original raw 64-bit SHA byte-for-byte can produce a false
rejection from last-bit BLAS/sklearn floating-point differences even
though the exact original finite-sample cutoff is reproducible.

The three-stage Battery contract has now been strengthened:

1. **At original fitting:** each candidate manifest record retains
   `normal_calibration_scores` as ordered Python JSON floats in
   ascending original normal calibration EV ID order, as well as the
   original `calibration_score_sha256` over the little-endian float64
   score-vector bytes and its previously recorded `threshold`.
   This is a reproducibility receipt for **known development
   calibration vehicles only**, not independently unseen test labels.
2. **Independent non-unpickling verifier:** without deserializing the
   model, checks the count and finite [0,1] range of stored scores;
   recomputes SHA256 of exactly the original float64 bytes using
   `struct.pack` and recomputes the original **finite-sample 90th
   order-statistic** cutoff: `ceil((n+1)*0.9)` and sorted
   `scores[rank-1]`. An edited threshold or calibration scores
   fail closed. The existing historical frozen develop_profiles_v7
   `cut` code and its thresholds remain unchanged.
3. **After byte verification and with explicit trusted-local opt-in:**
   loads each locally created saved model, hashes each source-response
   NPZ before use, then re-scores **all** original normal-only
   calibration vehicles (as well as one known training probe).
   The original read-only source cache is decompressed **once per
   profile** rather than once per EV. The new numerical predictions
   must match the attested original score vector at
   `rtol=1e-12, atol=1e-12`; the original threshold must still match
   the saved original scores **exactly**. It does not refit
   the model or recalibrate any threshold.

The postfit receipt records
`normal_calibration_scores_recomputed`,
`calibration_score_sha256_confirmed=true` and
`normal_only_threshold_recomputed=true`, while all
`independent_evs_scored=0` and EV scientific PASS flags remain false.

### Executed offline regression evidence

The synthetic saved-model smoke test now includes 14 cases:
old/response/combined inference, known-EV probes and SHA gate,
original response feature parity, missing/forged SHA, retuned
decision cutoff, a tiny 1e-14 re-score drift that must be tolerated,
and a material score change of 0.05 that must be rejected even if a
manifest hash is revised. **14/14 smoke tests PASS** on the local
Python 3.13.5 synthetic replica. Together with the previously
executed local downloader/extractor/scorer/bootstrap/Cao/readiness
tests, the latest composite local result is **107/107 PASS**.

Three additional adversarial **verifier** cases were committed for
tampered score bytes, retuned thresholds and missing calibration
values. The pre-existing final fitter tests were extended with
calibration vectors/digest assertions. Those entire fitter/verifier
suites, the actual pinned Python 3.12 Windows runner and live original
~1.5 GB NC2023 fitting **have NOT been executed** in the assistant
environment: 107 local passes do not include those tests, and cannot
be called a full-PR integration PASS.

This is an improvement in known-source **model/calibration artifact
integrity**. It is **NOT** a measurement of recall, FPR, AUC or AP on
new independent physical EV fault outcomes. Scientific Battery
Validation remains OPEN, with brand2 and brand3 failing their
frozen original development recall gates as recorded separately.
