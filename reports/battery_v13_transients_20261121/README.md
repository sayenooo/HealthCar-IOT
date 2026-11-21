# Battery V13: transient features improve development sensitivity

**Primary result:** the predeclared inner-selected policy reaches all numeric
development gates for brand3, but brand2 still fails recall. Full Battery EV
validation, G5 and G6 remain open. No existing V11 model was replaced.

## Executed result

| Profile | EVs | Faults detected | Recall | FPR | AUC | AP | Numeric development gates |
|---|---:|---:|---:|---:|---:|---:|---|
| brand2 | 49 | 10/16 | 62.50% | 2/33 = 6.06% | 0.7595 | 0.6814 | Fail recall |
| brand3 | 100 | 7/9 | 77.78% | 6/91 = 6.59% | 0.9505 | 0.5163 | Pass |

Historical V11 primary recall was 56.25% and 66.67%, respectively. These are
development comparisons on already-exposed vehicles, not independent estimates
of an improvement in a future fleet. The within-V13 old-feature candidates provide
the controlled comparison. Brand1 was not evaluated in V13.

The brand2 `transient__logistic` diagnostic candidate detects **12/16 (75%)** with
3/33 false positives (9.09%), AUC 0.8390 and AP 0.7115. All four numeric gates are
met for that candidate on the disclosed development predictions. However, the
predeclared INNER selector did not select it consistently; selecting it now because
of its OUTER result would be post-hoc selection. It is a research hypothesis for
a subsequent independently evaluated candidate, not a validation PASS or a
replacement for the primary result. `comparison.csv` discloses every candidate.

All six variants still miss brand2 EVs 215, 219, 239 and 240. The old shared miss
225 is detected by the transient logistic candidate, but is missed by the primary
selected policy. This supports further study of transient features while exposing
the remaining model-selection and missed-fault limitations.

## Protocol and provenance

The protocol, extractor, experiment code and first 14 tests were frozen before raw
feature extraction or real model evaluation in commit
`55339f7096edb3c66173bab80fe78247c48f30e3`.

- Exactly 240 classifier fits: two source profiles, five outer folds, three inner
  folds plus final fit per outer fold, six fixed candidates.
- All 149 target EVs retained; zero independent external EVs. Brand2 published
  label-only ID230 has no signals and was already outside the 49-EV cohort.
- Brand2: 194,245 raw snippets, 1,144 inverted-extrema snippets rejected, 239
  cross-vehicle duplicate snippets removed, **192,862 clean** snippets.
- Brand3: **29,598 clean** snippets, no QC removals. Total: **222,460 clean** snippets.
- Both original publisher archive SHA-256 values verified. Restricted pickle
  decoding, exact channel order, shape, finite values and increasing timestamps checked.

The new 22 features describe peak tails, jumps and consecutive exceedances in
voltage and temperature spreads. Each normal limit is the median of per-vehicle
99th percentiles over **normal FIT vehicles only**, giving vehicles equal weight.
Limits are recomputed inside each inner and outer split. Longest-run features are
fractions of the 128 samples, **not elapsed seconds**; no interpolation across
separate snippets is assumed. Labels identify vehicle faults, not failure times.

Six fixed candidates use old, transient or combined features, each with the V11
ExtraTrees or logistic estimator. The unchanged normal-only calibration order
statistic sets the decision threshold. The V9 inner-only ranker chooses the primary
candidate; outer outcomes do not alter candidates, limits, thresholds or selection.
Numerical-boundary abstentions remain in all denominators and are not healthy
verdicts; there were zero abstentions in the primary result.

## Verification

**19 tests passed without skips.** A separate read-only audit passed after checking
4,470 candidate prediction rows and 40 role groups. It independently recomputed
all 40 normal-limit pairs from the raw-derived caches, checked normal-FIT membership,
replayed inner selection and normal calibration, and reproduced reported metrics.
Corruption tests reject changed decisions, outer-to-inner leakage, false validation
claims and incorrect normal-limit membership.

Runtime: Python 3.12.14, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0.
No Windows runner or full-system integration execution is claimed.

## Reproduce

Requires the frozen processed vehicle tables and source files listed in
`docs/battery_v13_transient_protocol_20261121.json`, plus the original archives:

- brand2: `https://ndownloader.figshare.com/files/41519265`
- brand3: `https://ndownloader.figshare.com/files/41519169`

Source: Zhang et al., *Realistic fault detection of Li-ion battery via dynamical
deep learning approach*, dataset DOI `10.6084/m9.figshare.23659323.v1`, CC BY 4.0.
Exact archive hashes are pinned in the protocol and extractor. Store archives as
`battery_brand2.tar.gz` and `battery_brand3.tar.gz` in the chosen raw directory.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 scripts/experiment_battery_v13_transients.py --raw ../original_archives --cache ../v13_cache --out ../v13_result
python3 scripts/audit_battery_v13_transients.py --out ../v13_result --cache ../v13_cache
HEALTHCAR_V13_RESULT=../v13_result HEALTHCAR_V13_CACHE=../v13_cache python3 -m pytest -q tests/test_battery_v13_transients.py tests/test_audit_battery_v13_transients.py
```

Use a fresh output directory. A cache is reused only after provenance and byte-hash
verification. Full run evidence is retained in
`HealthCar_Battery_V13_Results_20261121.zip`; the repository includes summary,
all-candidate comparison, audit, test log, error diagnosis and delivery checksum.

## Decision

The finite V13 experiment is complete. Retain the positive brand3 development
finding and the brand2 transient-logistic hypothesis, together with the primary
failure. Do not change the acceptance gates or relabel development EVs as independent.
A full PASS still requires a fixed candidate/selection policy that meets the
required sensitivity and a compatible independent physical-EV evaluation cohort.
All reported candidates remain research-only.
