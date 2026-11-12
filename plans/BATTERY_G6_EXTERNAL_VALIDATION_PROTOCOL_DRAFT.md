# G6 Battery independent-EV evaluation — preregistration **DRAFT**

**Prepared:** 2026-11-12. **Status:** NOT FROZEN / NO INDEPENDENT TEST PERFORMED.

This document predefines decisions to be made **before** seeing any independent external outcomes. It does not give access to IVST data, certify a dataset, add model performance or turn a candidate into accepted evidence. The official field sample/full archives require the researcher's agreement to provider terms and a registration form.

## 1. Two different scientific questions

| Branch | Scientific question | Allowed outcome | Current G6 state |
|---|---|---|---|
| **Battery A** | Does a *frozen* anomaly detector identify independently evidenced battery faults in previously unseen **physical EVs/packs**? | Date-confirmed fault or service event and a contemporaneous, comparable negative control, both from independent source evidence | **BLOCKED**: no admissible independent fault labels and normal controls yet |
| **Battery B** | Does a *frozen* capacity / SOH estimator forecast an independently measured battery-capacity target for unseen EVs? | Reference capacity (Ah) or SOH (%) at an explicitly specified horizon, with method and uncertainty disclosed | **CANDIDATE ONLY**: reference target/OCV calibration and independent cohort not established |

In particular: **SoC is not SOH**, a flagged outlier is not a verified service failure, and a technical charging end-code is not a physical battery failure.

## 2. Mandatory source gates before any test result

- [ ] Original acquisition URL, version, date, license/contract approval, research-only rights and data SHA-256 recorded in a **private** source ledger.
- [ ] Confirm which physical EV and which replacement battery pack each anonymized record belongs to; do not count recording fragments/trips as independent vehicles.
- [ ] Cross-check that no external vehicle or underlying pack overlaps NC2023 development EVs or any fit/calibration/reference cohort.
- [ ] Confirm real raw columns, timestamps, units, current sign, SoC scale, voltage list and temperature list ordering, sampling gaps, duplicates and clock basis.
- [ ] For Battery A: require independently adjudicated fault type, source of event date, **start/notification-time rule**, verified negative controls, and proof no post-event/future sensor values enter inference.
- [ ] For Battery B: require **independent reference-capacity ground truth**, full measurement protocol, time of measurement, temperature/SoC condition, capacity nominal basis, error margin and the OCV–SoC handling rule.
- [ ] Confirm the external collection is not a reused open-split of known development vehicles and that source permission allows publishing *aggregated* results.

A missing gate remains **BLOCKED**; it must not be filled with pseudo-labels, synthetic defects or unverified assumptions.

## 3. Protocol to freeze before accessing holdout outcomes

1. **Population & unit:** one independently identified physical EV+pack is the test unit. Keep all its timestamps in a single split and group linked replacements/owners if source provenance requires.
2. **Eligible events:** specify A fault definitions and matching negative-control windows; for B specify capacity/SOH target at origin and horizon, in Ah or percentage points. These are **UNDECIDED until source evidence is inspected**.
3. **Temporal causality:** features/calibration at time `t` may use only information available at or before `t`; no future engineering labels, interpolation using future measurements, complete-cycle hindsight or reference capacity that would be unknown at issue time.
4. **Fixed model:** publish commit SHA, artifact digests, features, model version, normalization, cold-start policy, score aggregation, unavailable handling and review thresholds before releasing external labels for evaluation. NC2023 outer profiles are already disclosed development results — do **not** choose the winner by retrospective external results.
5. **Split:** disjoint physical EV+pack groups and explicit train/dev/test membership. Final independent holdout must have **no** threshold fitting, calibration, model selection, schema repair informed by its labels or cross-vehicle reference reuse.
6. **Missing data:** exclude only using predeclared source-quality rules and report exclusions by EV and label; never silently treat unavailable scores as healthy or negative.
7. **Uncertainty:** report numbers of unique EVs/packs, faults, eligible control EVs, exposure windows, calendar ranges and confidence intervals; avoid treating thousands of correlated snapshots as independent sample size.
8. **Negative result retention:** save failing metrics and reasons, no per-brand/per-profile post-hoc cherry-picking or acceptance flag override.

## 4. Pre-existing Battery A evaluation gates

The original HealthCar development targets remain: ROC-AUC **≥ 0.75**, recall on confirmed anomalous EVs **≥ 0.70**, false-positive rate on confirmed normal EVs **≤ 0.10**, and average precision **above the anomaly prevalence**. These are evaluation gates, **not achieved external metrics**.

Compute confusion counts from **one predeclared EV-level score per physical EV/pack**, at a threshold frozen without the independent external outcomes. Define event cutoff and aggregation rule first; never optimize threshold on the independent test. If no usable confirmed positive and negative EVs exist, report **NOT EVALUABLE**, not PASS/FAIL. Show per-source and per-profile outcomes only when predefined, and distinguish fully independent EVs from repeated windows.

## 5. Battery B evaluation

For capacity/SOH, preregister reference method, prediction issue time, target horizon, measurement tolerances and units **before** evaluating external records. Compare MAE in Ah or SOH percentage points to a corresponding frozen persistence/naive baseline on matched horizons and EVs, with signed error, error distribution, missingness and per-vehicle results summarized safely. An external benchmark-specific acceptance threshold is **not yet fixed**; do not invent one.

The INL 4-VIN capacity evaluation and NASA/CALCE laboratory cell SOH cannot be relabeled as Changan independent-EV acceptance.

## 6. Input/output release boundaries

Raw telemetry, VIN, timestamps linking to personal assets, signed access forms, proprietary OCV tables and any undisclosed labels stay **outside GitHub**. Public audit outputs are bounded schema/QC aggregates only, subject to provider data terms. Publish an accession reference and provenance information permitted by the license, plus aggregate confusion counts/metrics **only after** an authorized and admissible held-out evaluation.

Current public author sample: **one EV**, split into six RAR parts on GitHub. It can eventually test parser/feature compatibility *if use is permitted*, but **cannot establish unseen-EV generalization**.

## 7. Freeze decision

**Current decision: HOLD.** The eligibility rules above are a *draft design*. Before final preregistration record source-access approval, reviewed schema, actual labels and independent EV/pack provenance; freeze a versioned protocol with a commit hash **before** opening external test labels. Never edit that frozen version based on external results; publish any deviations as deviations.
