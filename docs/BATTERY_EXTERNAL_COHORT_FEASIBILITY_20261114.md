# External EV Battery cohort admissibility: frozen v11 vs Cao, EVBattery, Xie

**Date:** 14 Nov 2026. **Decision:** METADATA SCREEN ONLY. **Independent physical passenger-EV battery fault validation remains OPEN.** This is not an external test or a new model.

## The exact HealthCar v11 contract (read from frozen project sources)

- `scripts/conditional_response_v10.py` has the raw channel contract:
  `volt`, `current`, `soc`, `max_single_volt`, `min_single_volt`,
  `max_temp`, `min_temp`, `timestamp`.
- Clean source records are 128 × 8 samples per charge snippet, each vehicle
  represented by multiple verified snippets. Time must increase strictly
  within each snippet, and the two extrema pairs must not be inverted.
- Frozen historical vector has **324 aggregate features**, including
  `cell_voltage_spread` and `temperature_spread` statistics.
- v11 adds **12** normal-FIT-only conditional response features and performs
  profile-specific nested development selection. The saved 1,388 outer
  predictions **are not a deployable single frozen all-profile estimator**.
- Original four numeric gates remain AUC >= 0.75, recall >= 0.70,
  FPR <= 0.10 and AP > prevalence **per claimed profile**.

The script `scripts/audit_battery_external_schema.py` verifies the frozen
source SHA-256 of the feature-name list and original response extractor
against the original `feature_augmentation_v11_freeze.json`, reads its
actual AST `CHANNELS` and 324 saved feature names, validates the external
candidate metadata structure and reports scientifically unproven inputs
without loading any model or downloaded telemetry.

## Candidate assessment

| External release | Grounded strength | Blockers for direct **v11 external validation** |
| --- | --- | --- |
| **Cao (DTI/QAS/GIS)** | Paper/Zenodo report 18.2M points, 515 vehicles; third-party archive census: **514 vehicle folders** and **61 positively labeled** among 473 DTI/QAS vehicles, **41 GIS unlabeled** | Public pickles have no physical timestamps; cell-voltage and other names are **third-party inferences**, temperature only one measured scalar, max/min temperature not released; four fault categories are mentioned in paper but the downloaded vehicle label table carries one binary label. 515 vs 514 remains a documented discrepancy. **Cannot build faithful frozen 128×8 input.** |
| **EVBattery (He et al.)** | Three source archives, **464 vehicles with data**, 128×8 snippets of the same nominal channels, vehicle-level anomaly labels (31+1+16 positives), related to HealthCar's development source | Confirmed overlap: **all 49 data-bearing EVs of battery_dataset3 are the same physical fleet as NC2023 `brand2`**, remapped identities. Reusing all 464 would leak subjects. Remaining 415 are **not yet independently verified as entirely nonoverlapping** with any of 347 exposed development subjects. Published volt/current/temp were perturbed/interpolated; timestamps randomly shifted/scaled, so causal/physical timing and feature distribution require independent verification. No final frozen all-profile model. |
| **Xie et al. 2026** | **271** pilot swappable light-mobility battery packs, third-party schema audit reports **83 fault-bearing devices** with voltage cell channels and engineer/laboratory fault evidence | Not passenger EV traction packs; sparse irregular, hardware-triggered + hourly measurements; no compatible released SOC channel; cannot form ordinary dense 128×8 snippets without inventing data. Selected pilot prevalence not field prevalence. **Different-domain research, not direct target-passenger-EV acceptance.** |

**Important overlap nuance:** the third-party catalog's `evbattery` release-level
fault count (32 when overlapping units are deduplicated) and the original
`EVBattery` publication's per-archive positives (31+1+16=48) are **different
counting frames**; do not interchange them. No external vehicle has been
scored in this HealthCar feasibility audit. A reported label is not
necessarily a dated physical failure/onset.

## Evidence references

Primary:
- [Cao paper](https://www.nature.com/articles/s41467-025-56832-8),
  [Cao original data](https://zenodo.org/records/10656500)
- [He et al. EVBattery paper](https://arxiv.org/abs/2201.12358)
- [Xie 2026 data](https://zenodo.org/records/18328701),
  [Xie article](https://doi.org/10.1016/j.xcrp.2026.103154)

Secondary, independently maintained schema/overlap audits (not a publisher
guarantee; these metadata alone are insufficient for HealthCar acceptance):
- [Cao schema](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/cao_SCHEMA.md)
- [EVBattery schema and NC2023 source overlap](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/evbattery_SCHEMA.md)
- [Xie schema](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/xie_SCHEMA.md)

## How to re-run the source-only triage

```powershell
python scripts/audit_battery_external_schema.py
python -m pytest -q tests/test_audit_battery_external_schema.py
```

This only checks the Git-committed contracts and conservative public-metadata
registry `docs/battery_external_source_triage_20261114.json`. It requires no
large downloads or model dependencies. It is **NOT** proof of correct
label interpretation, raw data licensing/completeness, physical EV independence
or numerical predictive performance. Neither test command was run by GitHub
Actions as of this checkpoint because jobs could not acquire runners.

## Next scientific acceptance gate

1. Freeze a single deployable v11 model/normal-calibration/threshold artifact,
   preprocessing + quality rules, scope/profile mapping, and cryptographic
   identity **before** any unseen target labels are used.
2. Select **one** genuine passenger-EV cohort with a verifiable vehicle
   crosswalk and 128×8-equivalent BMS records; exclude all overlapping
   physical vehicles, including the 49 documented EVBattery/NC2023 matches.
3. Confirm true normal controls, fault adjudication, label unit and timing.
   A vehicle label without incident time supports retrospective detection
   **only**, not lead-time prognosis.
4. Freeze a preregistered transfer scheme. Preserve abstentions for missing
   features rather than substitute current/SOC/temp or interpolate fault
   windows to make them look healthy.
5. Score one untouched external cohort once and report vehicle-level
   denominators, TP/FN/FP/TN, AUC, AP, uncertainty intervals, temporal
   violations and per-profile fixed gates, including failures.

Until all five are fulfilled: **Battery EV Validation = ACTIVE/OPEN.**

## Concrete public overlap crosswalk reverified against HealthCar frozen IDs

In addition to reading a secondary loader's overlap conclusion, retrieved the
underlying [published 49-pair correspondence](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/reports/facts/_cache/zhang2023_evbattery_pairs.json)
and the [public overlap report](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/reports/facts/_cache/zhang2023_evbattery_overlap.json).
The third-party report counts **49 confirmed one-to-one EV matches** using
exact/fingerprint and tolerated storage-resolution alignment; source IDs are
reassigned across releases, so comparing only the displayed integer IDs is
insufficient.

I then independently compared **all 49 keys** of that public crosswalk to
the `car` column of HealthCar's *actual* saved, 49-row
`data/processed/brand2_vehicle_features.csv`: **49/49 exact ID-set match**,
all 49 target EVBattery IDs distinct, **0 unaccounted-for development
vehicles**. Frozen `feature_augmentation_v11_freeze.json` already pins the
entire brand2 CSV digest. This is a proof of matching published anonymized
identities in this *known overlapped subgroup*; it is **not** proof that the
other EVBattery groups are unseen, fault-dated or representative.

Saved explicit source-attributed, dataset-derived, noncommercial-use overlap
crosswalk to
`docs/battery_brand2_evbattery3_public_overlap_20261114.json`.
The source-only guard `scripts/audit_battery_external_schema.py` now checks
this one-to-one mapping **against the exact SHA-256 frozen 49-vehicle
development CSV**. It refuses deletion, aliasing, reassignment or a false
zero-overlap claim for the shared group, before any new external scoring.

`python scripts/audit_battery_external_schema.py` is **metadata/saved-contract
triage only**. Even a complete 49/49 correspondence does not grant a
scientific or independent Battery EV Validation PASS.
