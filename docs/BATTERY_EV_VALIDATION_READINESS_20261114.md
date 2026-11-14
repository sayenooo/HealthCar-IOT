# Battery EV validation: readiness audit — 14 November 2026

**Status: ACTIVE / full EV validation OPEN.** Successful G5/G6 original-source reproducibility on Windows is separate engineering evidence, NOT evidence of a correctly detected independent physical EV fault.

## Independently recomputed v11 development results

Inputs: battery/ev_validation v11 saved outer_selected.csv, summary.json, verification.json and the previous error-analysis/full-history reports.

| Frozen primary (all-policy) profile | EVs | TP/anomalies | FP/normals | Recall | FPR | AUC | AP | Numeric gate |
|---|---:|---|---|---:|---:|---:|---:|---|
| brand1 | 198 | 21/30 | 13/168 | 70.00% | 7.74% | 0.8730 | 0.5734 | PASS |
| brand2 | 49 | 9/16 | 2/33 | 56.25% | 6.06% | 0.7746 | 0.6693 | FAIL recall |
| brand3 | 100 | 6/9 | 7/91 | 66.67% | 7.69% | 0.9426 | 0.4733 | FAIL recall |

Direct read-only recomputation of all 1,388 saved rows verified **12/12** source-by-policy confusion matrices. Tied-score ROC-AUC and average precision agreed with all 12 frozen summary records to within 5e-16. All 347 source-scoped EV identities have been previously disclosed; no new independent EV cohort was tested. The original source-based v11 run reports 719 verification checks, which were not repeated by this manual arithmetic audit.

Original gates are fixed: AUC >=0.75; Recall >=0.70; FPR <=0.10; AP > anomaly prevalence for **each claimed profile**. No posthoc profile-specific winner substitution.

Five brand2 anomalies (215, 219, 225, 239 and 240) are missed by all six candidates. Even the descriptive union achieves only 11/16, below the required 12/16. Full-history testing of fixed ExtraTrees reduced detected anomalies from 11 to 9, so repeating the same developed EV cohort will not establish independent acceptance.

## New code in this research branch

- scripts/audit_battery_v11_scoped.py independently recomputes all profiles/policies from existing v11 CSV, verifies no changed/missing/duplicate EV identities, stable labels, binary decisions against raw model score thresholds, AUC/AP including ties, saved metrics and original development scope. No fitting, downloads or original source writes.
- tests/test_audit_battery_v11_scoped.py contains 8 adversarial checks (scope spoofing, missing/duplicated EVs, changed labels, changed decisions, score NaN and saved-metric drift). All **8 local synthetic checks passed on Python 3.13**; new branch has not been fully re-executed on pinned Windows Python 3.12.
- The script always produces independent_external_ev_test_performed=false and full_battery_ev_validation_passed=false. Passing development arithmetic is **not** full battery acceptance.

From user Windows CMD, after fetching branch research/battery-independent-ev-validation-20261114 into existing G5 worktree, run:

    "%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" -m pytest -q tests\test_audit_battery_v11_scoped.py
    "%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\audit_battery_v11_scoped.py --report "%USERPROFILE%\Documents\HealthCar_battery_dev_audit_001.json"

This does not re-run costly G5/G6 or change successful _009.

## External data discovery — candidates only, NOT downloaded or evaluated

**First candidate for schema audit:** Shenzhen Autosun / Hong Kong Polytechnic University, Mendeley v3, DOI 10.17632/c7gg94tmvz.3. The public description reports 21,175 charging sequences and 1,547,432 points covering 10,154 reported EVs, charging voltage/current, power, SOC, charger-gun temperatures and binary fault labels. Critical open issues: confirm persistent vehicle ID, class labels versus charger shutdown, fault timing, label provenance, nonoverlap with 347 known NC2023 EVs, feature/sample compatibility. This dataset lacks confirmed NC2023 cell-level channels and must **NOT** be directly fed into v11 as a supposedly compatible holdout.
https://data.mendeley.com/datasets/c7gg94tmvz/3

**Known blocked schema:** Cao et al. Zenodo 10656500 GIS 41 anonymous groups lack demonstrated fault label and event-time mapping in previously audited extract. DTI schema and preprocessing are unresolved; do not invent labels from folder numbers. https://zenodo.org/records/10656500

**Restricted candidate:** Li et al. Zenodo 18505707, voltage snapshots and snapshot labels for a separate in-service study; Zenodo displays file access as restricted. Availability, verified physical independence and feature compatibility unknown. https://zenodo.org/records/18505707

**Not a field EV holdout:** MATLAB-simulated fault dataset 10.17632/t42ynjk936.2. https://data.mendeley.com/datasets/t42ynjk936/2

## Required frozen next-stage protocol

1. Confirm original archive, license, units, actual channel list, timestamp meaning and input availability at prediction time.
2. Verify genuine vehicle/pack identities and explicit nonoverlap with development data; do not equate additional snippets with new EVs.
3. Verify fault adjudication, positives and controls, event timing if claiming lead time, and label scope (session failure is not necessarily battery failure).
4. Before opening external labels, freeze a single model artifact and its model/feature/QC/scaler/calibrator/threshold hashes. Current nested-v11 fold selections are NOT an independently deployable all-profile model by themselves.
5. Score strictly once with the original AUC/Recall/FPR/AP gates per claimed profile; include denominators, confidence intervals, abstentions and subgroup limitations. Never tune to external labels after viewing outcomes.
6. Keep live-SOH, fault-onset prognosis and all-EV integration as separate OPEN goals until compatible ground truth.

Current next action: obtain candidate schema + a small deidentified file/sample and execute source/label/identity feasibility audit. There is **no** new physical-EV model evaluation or complete Battery EV Validation PASS in this package.

## 14 November metadata verification — Autosun Mendeley v3 (eligibility NOT established)

Authoritative source: https://data.mendeley.com/datasets/c7gg94tmvz/3 (Mendeley Data v3, DOI 10.17632/c7gg94tmvz.3; published 8 October 2024). It describes 30 Shenzhen charging stations, eight owner groups, October 2020–October 2023, 21,175 charging sequences, 1,547,432 sampled points and a reported 10,154 EVs. Two listed processed workbooks: processed_data.xlsx and processed_data_longer_than_30.xlsx. **The actual workbooks have NOT been downloaded or parsed** as part of this checkpoint.

**Critical published identity limitation:**
- id = one data point, not a physical EV ID.
- transaction_id = one charging sequence, not a physical EV ID.
- class_judge = one data owner/partition index, not a physical EV ID.
- The publicly displayed field dictionary does **not** list a persistent anonymized physical-EV ID or a sequence-to-EV mapping. The paper's aggregate statement of 10,154 EVs does NOT prove that this public release supports truly independent whole-EV splitting. The actual files may have additional columns; no claims about their contents beyond the published dictionary are made here.

**Critical feature mismatch:** charger-side chargingv, charginga, power, SOC and charging-gun temperatures cannot stand in for NC2023 average/min/max CELL voltage and cell temperature. Current v11 NC2023 anomaly classifier must NOT be evaluated using silently substituted charger-side fields. A charger-side task would be a separate preregistered representation/model; old NC2023 development EVs cannot count as an unseen test.

**Critical label timing:** the description groups engineer-reported thermal runaway, cell imbalance and short circuit with station-initiated high-temperature disconnection. Binary label scope (vehicle/sequence/sample), source fault-onset timestamps and engineering adjudication were not demonstrated. Retrospective detection cannot be called early warning or failure prognosis.

**Scientific status:** SCHEMA_METADATA_REVIEWED; VEHICLE_IDENTITY_BLOCKED; CELL_FEATURE_COMPATIBILITY_BLOCKED; LABEL_TIMING_UNVERIFIED; NO_MODEL_SCORED; NO_INDEPENDENT_EV_PASS.

**Next unblock inputs:** original archive hashes and sheet schema; privacy-safe persistent vehicle identifiers and crosswalk from transaction ID; verified label scope/type/timestamps; precise units/channel mapping; nonoverlap with all 347 exposed NC2023 EVs; timestamp and group split protocol fixed before outcomes opened. No global model threshold or acceptance change.

## 14 November additional field-data registry crosscheck (NEW candidate metadata; no new evaluation)

Inspected the externally maintained [Public Battery Field Data dashboard](https://astrolabe-analytics.github.io/public-battery-field-data/dashboard/) and its [open loader registry](https://github.com/Astrolabe-Analytics/public-battery-field-data). This is a **third-party catalog**, not a new split of HealthCar v11. The live dashboard currently lists 35 releases; the October 2026 paper [arXiv:2610.05811](https://arxiv.org/abs/2610.05811) initially described 22 releases. Do not mix counts across versions.

| Catalog entry | Release-level metadata | HealthCar Battery v11 eligibility |
| --- | --- | --- |
| `cao` (Cao et al., Beihang) | Catalog reports 514 passenger EV units, 61 labeled/reported faults and a loaded sample slice with 225 columns. It explicitly labels field names/units/timestamps **inferred**, not guaranteed by the original release. Original paper mentions 515 vehicles; reconcile the registry/version/vehicle accounting before any claim. | **PROMISING FOR RESEARCH SCHEMA AUDIT, NOT ELIGIBLE YET**: original DTI/QAS/GIS source partitions, persistent pack identity, label-to-vehicle/time mapping, exact NC2023 feature compatibility, positive/normal independent controls and development overlap must all be established first. |
| `changan` (300 EVs) | Longitudinal EV telemetry, catalog reports **0 faults**, manually downloaded split archive around 74 GB. | Potential SOH/generalization research only. **Not a supervised fault-positive validation cohort** without independent verified fault outcomes. |
| `shenzhen_charging` | Catalog reports 31,449 charging sessions and 5,680 labeled/reported **session** faults. | Session/charger labels are **not physical EV battery failures**. No verified persistent EV ID or NC2023 cell-level input. |
| `ku_leuven_bev` | 2 passenger EVs, catalog reports 0 faults. | Operational data exploration only, not enough to validate fault recall/FPR. |

Catalog numbers are descriptive release metadata, not verified HealthCar experiments or source-file-level label proof. The separate Autosun Mendeley v3 metadata review above remains applicable. Do **not** download bulk archives without confirming size/license/use permission, and do not retrain or switch frozen thresholds after viewing external outcomes.

**Recommended immediate eligibility audit for `cao`**: first obtain and inspect the small public registry schema/loader metadata without downloading ~38 GB of raw telemetry; request authoritative field names, original fault classes, a physical-EV-level non-overlap key, fault event scope/timing and label/control examples. If any are absent, mark this candidate `BLOCKED_SCHEMA_OR_LABELS` rather than pretending it closes Battery EV Validation. Dataset source: [Cao et al., Nature Communications 2025](https://www.nature.com/articles/s41467-025-56832-8).

## Saved-v11 four-policy overlap diagnostic (descriptive only; NOT a new classifier)

Independent read-only recomputation from the frozen `outer_selected.csv`,
comparing `all`, `combined`, `old`, `response` per same EV. The following
OR/union takes **any** policy's positive prediction; it is a **retrospective
upper-bound diagnostic**, not a deployable threshold or prespecified
held-out decision rule:

| Development profile | Anomaly vehicles detected by at least one saved policy | Normal vehicles falsely flagged by union | Recall (union) | FPR (union) | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| brand1 | 23/30 | 21/168 | 76.67% | 12.50% | False-positive gate exceeded |
| brand2 | 9/16 | 2/33 | 56.25% | 6.06% | Recall gate still fails |
| brand3 | 7/9 | 11/91 | 77.78% | 12.09% | False-positive gate exceeded |

Seven positive brand2 EV IDs in the saved four-policy results (215, 219,
225, 239, 240, 243, 247) are missed by **all four saved policy
predictions**. The earlier *five* shared misses reported among **six raw
candidate variants** is a different comparison set, not an inconsistency.
IDs here are the original anonymized saved development identities.

This diagnostic rejects a simplistic policy-OR shortcut: it does not
simultaneously meet recall and FPR targets in any of the three profiles.
It must **not** be used to select a post-hoc policy, alter frozen thresholds
or claim the 347 exposed development EVs are an external holdout. The
correct next gate remains a compatible independent physical EV cohort with
real fault/control ground truth and a preregistered scoring protocol.
