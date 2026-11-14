# Battery v11 research-only scoring interface — 14 November 2026

**Status: SOURCE_PROFILE_RESEARCH_SCORE_ONLY_NOT_EV_VALIDATION.**
No independent EV fault assessment, prediction of a dated future failure,
universal vehicle model, or production deployment is authorized.

## Why this interface exists

The v11 development experiment trained fold-specific models. Draft PR #33
adds a candidate-fit builder for the three *already disclosed* NC2023
profiles. A model artifact alone is insufficient: scoring requires an
exact, safely checked sensor/preprocessing contract. Without such a
contract, a saved model could be fed 324 unrelated values in the wrong
order or an incompatible set of 128x8 snippets.

`scripts/score_battery_v11_candidate.py` supplies **pure
research-scoring functions**, without filesystem access and without
loading or deserializing model binaries. It is intentionally *not* a
deployable command-line service. It accepts only already-trusted
in-memory model bundles and explicitly supplied data. It does **not**
try to infer a vehicle's source profile from the true fault label or
silently route an unseen EV to a selected model.

## Frozen input/output contract

- Seven sampled channels in this exact order:
  `volt, current, soc, max_single_volt, min_single_volt,
  max_temp, min_temp`; eighth is `timestamp`.
- For response/combined modes, raw input is a nonempty
  `(N, 128, 8)` NumPy array or list. Every value must be finite, time
  strictly increasing *within* each snippet, maximum cell voltage no
  lower than minimum, and maximum temperature no lower than minimum.
  Invalid inputs are rejected without imputation or repairs.
- The 9-dimensional v10 operating-point design and four response targets
  are **numerically derived by the original unchanged v10 formulas**.
  The saved normal-only StandardScaler, Ridge and four reference standard
  deviations produce 12 residual statistics: median, 90th quantile and
  top-ceil(10%) mean for each response target. These exact v11 statistics
  are reconstructed *without fitting on the scored vehicle*.
- The original 324 aggregate sensor features must be provided as a
  mapping with exactly the original 324 ordered feature **names**.
  Additional or missing keys, boolean/string/nonfinite values are
  refused. Ordering is taken only from the bundle's frozen original
  324-feature-name list. The builder now stores that list separately
  as `old_feature_names` plus `source_profile`.
- `old__*` requires only 324 original aggregates;
  `response__*` requires the 12 response features and no old mapping;
  `combined__*` requires both in strict 324+12 ordering.
- No model selection, threshold adaptation or retraining at scoring
  time. Only `predict_proba` column associated with class 1 and
  the saved **strict `>` normal-only** threshold are used.
- The returned `review_flag` is an **unvalidated source-profile
  research output**, not a verified physical fault event, safety alert,
  probability of failure, SOH, RUL, or maintenance instruction.

**Important limitations:** The interface validates numeric shapes and
ordering. It does **not** independently verify that externally supplied
324 values were really computed by the frozen NC2023 256-snippet
reservoir preprocessing. A correct future source-to-feature builder,
an explicit domain/profile selection rule, independent VIN overlap
forensics and adjudicated incident/control timestamps are still needed
before any external EV scientific claim. The name `raw_anomaly_score`
denotes the classifier's positive-class output, **not a calibrated
physical fault probability**.

## Trust boundary

No untrusted model is deserialized here. A caller must **first**
independently verify model and builder bytes against its trusted
provenance and then load only the joblib file that it generated
locally. `joblib.load` can execute code when given a malicious file;
never load a downloaded/untrusted candidate merely because some JSON
manifest claims a matching hash. External source or scoring records must
never train or change models after the prospective test is frozen.

The fit script includes `source_profile` and `old_feature_names`
in the saved bundle; this change does not alter the frozen 2026-11-05
v11 original development code, old experiments or existing model bytes.

## Verified local tests and provenance

`tests/test_score_battery_v11_candidate.py` contains **33** tests:

- v10 extractor/design numerical parity against a separate formula;
- 12 response features against explicit reference aggregation for
  snippet counts 1, 2, 5, 9, 10 and 30;
- deterministic old/response/combined scoring with flags explicitly
  refusing any claim of independent EV validation;
- invalid shape/channel count, timestamp, extrema, NaN/Inf,
  wrong/missing/extra old-feature keys, feature ordering, classifier
  class order, threshold, scope and group inputs;
- **trusted locally-generated joblib roundtrip** parity in each of
  old/response/combined modes.

**Result on isolated local Python 3.13.5:** `33 passed`.
The exact GitHub source **blob SHA-1**
`1d2569f47b65dffaedb1d04909a3e02bfb1484cf`
and test **blob SHA-1**
`6bd08c056bfcc402970ae1b0992db27b6aa67936`
were matched against the executed local files. These tests do *not*
establish that a real NC2023 final-development fit occurred; they do
not cover all PR #33 modules on Windows, GitHub Actions, or any new
physical EV test. The original three large archives remain unavailable
to this session, and Battery full EV Validation remains **OPEN**.

Windows full source-only suite (when this PR branch is checked out):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_battery_v11_final_windows.ps1 -TestOnly
```

The Windows command additionally checks frozen v11 evidence and the
two fitting/verifier modules. Its full execution has not yet been
verified by the current session. Do not merge this Draft to `main`
or report a G5/G6 full acceptance based only on scoring unit tests.
