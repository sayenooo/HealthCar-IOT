# HealthCar Battery v11 — verified research readiness (2026-11-15)

## Executive scientific finding

**Frozen primary-policy development results do NOT meet all three profile-specific gates.**
This is distinct from independent EV fault validation, which is still
**OPEN** with no genuinely unseen incident-labeled cars evaluated.

This document uses the repo's **original** `20261105_feature_augmentation_v11`
report and its immutable saved SHA256 evidence, not new synthetic tests
or an external test cohort.

- Original source file:
  `components/battery/ev_validation/reports/experiments/20261105_feature_augmentation_v11/summary.json`
- Original frozen SHA256 from the saved `EVIDENCE_SHA256.json`:
  `b49bd0a84edd9e6d9e454ea3762dde24e07a77ce5dab35fe173aa57dd0ae8c40`
- Original `summary.json`: `status=NESTED_DEVELOPMENT_ONLY`,
  `source_evs=347`, `primary_policy=all`,
  `independent_final_test=false`,
  `full_battery_ev_validation_passed=false`,
  `all_profile_primary_gates_met=false`.

| Source profile | Cars | Positive / normal | TP / FN | FP / TN | ROC-AUC | AP | Recall | FPR | Main gates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| brand1 | 198 | 30 / 168 | 21 / 9 | 13 / 155 | 0.8730 | 0.5734 | 70.00% | 7.74% | PASS (development only) |
| brand2 | 49 | 16 / 33 | 9 / 7 | 2 / 31 | 0.7746 | 0.6693 | 56.25% | 6.06% | FAIL recall |
| brand3 | 100 | 9 / 91 | 6 / 3 | 7 / 84 | 0.9426 | 0.4733 | 66.67% | 7.69% | FAIL recall |

Predeclared per-profile criteria: ROC-AUC >= 0.75,
fault recall >= 0.70, false positive rate <= 0.10, AP > fault share.
Each source must satisfy **all four**. Recall is computed from
`TP/(TP+FN)` at the **vehicle** level, not from the total number of
charging snippets or by pooling all profiles into a single flattering
average. A high AUC alone does not pass the recall gate.

## Decision and actions

1. **Do not label Battery EV Validation PASS.** Two frozen original
   development profiles missed the 70% fault recall criterion and
   no genuinely held-out external physical-fault cohort has been
   scored. A source-specific final-development fit is not a fresh
   test and cannot transform historical validation outcomes.
2. The existing draft PR #33 may still finish reproducible
   final-development **model fitting**, SHA-reattestation and
   trusted-local execution smoke on the original NC2023 archives.
   Keep their status `DEVELOPMENT_ONLY` even if all software checks pass.
3. To improve model performance later, preregister a separate
   training-only candidate generation plan **without reusing any
   outer development measurements to choose or tune candidates**.
   Preserve every unsuccessful experiment and the frozen original
   evidence. The original 347 EVs are already development-exposed.
4. Independently audit external physical fault labels and source
   disjointness for Cao et al. before running any final model on
   outside vehicles. Do not fabricate missing channels to make
   unrelated public charge-session datasets appear compatible.

## New reproducible testable gate

Added `scripts/audit_battery_v11_scientific_readiness.py`.
The script is **stdlib-only, read-only**, verifies the original
summary SHA256, checks the original development flags and the
347-vehicle denominator, recomputes recall/FPR/prevalence from
TP/FN/FP/TN per profile, validates all original `gates_met`
flags, and prints a JSON report including the two failed profiles.

In Windows CMD inside the PR #33 repository:

```bat
py -3.12 scripts\audit_battery_v11_scientific_readiness.py
```

The Windows Battery launcher also runs it during the frozen
source preflight. A successful process exit means the historical
evidence is **internally consistent**, **NOT** that development
gates passed or independent EV validation passed. The report
always records `independent_external_evs_scored=0` and
`external_physical_ev_validation_passed=false`.

Seven synthetic unit cases were executed against the exact
committed source and test Git blobs, exercising two recall failures,
modified SHA, altered confusion counts, gate mismatch, false
external PASS, duplicate profile and fail-closed CLI.
Together with 93 previously available offline source tests:
**100/100 PASS** on Python 3.13.5 in the assistant runtime.

Exact Git blob SHA-1:
- Script: `e19981a48172f2dbc177226399824038d47ed255`
- Tests: `fe55dc0590ec4c42d3482576fad0b9d82dfbe63c`

**Limits:** No original >1.48GB NC2023 archives could be obtained
from the assistant's restricted network. The user-private GitHub
repository is accessible through its connected account, but this
does not grant an environment executing code in the user's
Windows machine. GitHub Actions has previously failed before a
runner was assigned. Neither the full new pinned Windows suite,
real three-model fit nor fresh external EV-label evaluation has
run. The research gate must remain OPEN until those separately
verified evidences exist.
