# Battery v11 final-model freeze readiness — 14 November 2026

**Readiness:** `DEVELOPMENT_REPLAY_AUDITED_FINAL_FREEZE_MISSING`.
This is a **read-only gate** and an actual engineering blocker, not a failure
of the saved development experiment or permission to reuse old test outcomes.

## What is already frozen

The historical v11 development protocol is
`protocols/feature_augmentation_v11_freeze.json`, and its saved
`EVIDENCE_SHA256.json` pins the experiment's CSV/JSON results. The saved
`selection.csv` contains **60 unique** source / outer-fold / policy choices
(3 profiles × 5 folds × 4 policies). Among the 15 primary `all` choices,
**all six** methods appear at least once: `old__et`, `old__logistic`,
`response__et`, `response__logistic`, `combined__et`,
`combined__logistic`. These are **fold-specific development choices**, not
six saved deployable estimators and not a single complete final model.

The only existing `model.joblib` in this validation directory belongs to
the **2026-10-22 brand3 source-transfer** experiment. Its saved
`selection_locked_before_test.json` explicitly says it was trained on
**NC2023 brand1** and calibrated on **NC2023 brand3**, with the original
ExtraTrees method. The historical transfer report shows
**TP 0/6 and FP 7/59** on its source test; that result is preserved as
FAIL. This joblib must never be described as a final v11 model.

## New code and behavior

`scripts/audit_battery_final_freeze.py` verifies:

- Original v11 protocol is still tagged **DEVELOPMENT_ONLY**, and the saved
  summary still has 347 exposed source EVs, `NESTED_DEVELOPMENT_ONLY`,
  primary `all` policy and **no independent/final PASS**.
- Frozen source script and 324-feature-name list match their committed
  protocol SHA-256 checksums.
- Saved `selection.csv` and `summary.json` match the experiment's
  `EVIDENCE_SHA256.json`; exactly 60 unique allowable method choices
  cover all 3 profiles, 5 folds and 4 predeclared policies.
- Old `selection_locked_before_test.json` remains correctly identified as
  brand1-trained/brand3-calibrated **legacy** work.

Normal metadata audit (0 exit only for a trustworthy blocker report):

```powershell
python scripts/audit_battery_final_freeze.py
```

Strict readiness gate, designed to **exit nonzero while no final v11 model
has been created**:

```powershell
python scripts/audit_battery_final_freeze.py --require-ready
```

Neither command loads/unpickles `joblib`, downloads datasets, retrains,
chooses thresholds, generates risk scores or alters any repository file.
The strict gate never returns PASS yet; a separate preregistered fit/freeze
workflow and independent source evidence will be required before it may do so.

**Tests:** `tests/test_audit_battery_final_freeze.py` has 14 isolated
synthetic fail-closed cases. The matching stand-alone checker code was
authored and executed in the current audit environment (Python 3.13.5):
**14 passed**. This is *not* a Windows Python 3.12 full-repository run or
a GitHub Actions PASS; current hosted CI jobs have `runner_id=0`.

## What the actual final model must contain before external scoring

1. **Locked target:** fault label semantics, decision window and profiles,
   including abstention when one of the eight required channels is unavailable.
2. **One fixed selection rule** based *only on development folds*, with
   frozen method/feature group and hyperparameters, not the saved external
   outcomes or retrospective `brand3/combined` performance.
3. **One full-development fitting protocol** (possibly separate locked
   profile models if scientifically justified), with source-side fit and
   normal-only calibration EVs isolated. Need explicit choices about how
   v11's normal-response Ridge, scaler and feature aggregation are fitted.
4. **Immutable artifacts:** model weights, all scalers/normalizers,
   response-model coefficients, 324 or 336 ordered feature schema,
   preprocessing/version identity, threshold and calibration definition,
   complete training/label/role manifest, SHA-256 of each file, and a
   reproducible one-command scoring interface.
5. **Pre-test lock:** register hashes and source identities before any
   unseen target labels or test scores are opened. No posthoc threshold
   changes. Test on nonoverlapping **real passenger EVs** with compatible
   measured channels and adjudicated fault/normal controls.

Only after all of these is independently verified should the separate
external-scoring gate run. Passing that gate still does **not** imply
real-time failure onset prediction or live vehicle deployment.
