# Preregistered descriptive VW ID.3 comparison — TUM Bilfinger 2025

**Frozen analysis choices before first real-data paired run:** 13 November 2026.  
**Status:** predeclared method, **no paired results in this document**.

## Scientific question and admissible claim

Are within-row cell-voltage spreads measurably different in the **paper-labelled defective** VW ID.3 recording relative to a **different published comparison-recording** of the same model, when conditioned on the reported BMS SoC and (when possible) the charging current?

This is a **two-vehicle descriptive case study**, not a held-out Battery A model test, a proof of a unique causal defect signature, or a prospective fault-warning/healthy-vs-fault classification. The reference vehicle is **not independently adjudicated healthy**. We will not estimate sensitivity, specificity, ROC-AUC, fleet prevalence or fault onset time from two vehicles or count individual rows as independent EVs.

## Original source / exactly chosen recordings

- [TUM mediaTUM 1765567](https://mediatum.ub.tum.de/1765567), published 2025 Bilfinger et al. dataset; 29 member SHA-512 checksums supplied with the original archive, verified by `published_member_checksums`.
- **Paper-identified fault case:** `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect.feather`.
- **Predeclared model-matched comparison:** `VW_ID3_JB_8A_CEE7_FTM_2024.feather`. This is a separate recording with no fault claim in the source filename, not an independently established healthy EV with negative follow-up. Its reuse in the 2024 Bilfinger publication is known; its exact physical linkage to other HealthCar cohorts is unverified.
- Do not select a new control after inspecting the difference. Missing member or unmatched sensor contract must be reported as **BLOCKED**; no silent substitution.

## Predeclared feature contract

- Measured source fields only: `SOC` (%) and `I` (A), `U` (V), plus **108 numerical `cell_voltage_N` channels** representing physical series positions. No author-derived `Q/E`, model-output channels, external thresholds or fitted features.
- Each usable row must have finite values for all required channels and BMS SoC in [0,100]. Do not silently impute missing cell voltages or trim large spreads as `bad`: these may be relevant observations. Count the omitted rows.
- Within-row voltage spread in **mV** = 1000 × (max cell voltage - min cell voltage). Also record median-minus-min and max-minus-median gap to distinguish lower and upper extremes. This is descriptive, not a diagnosis.
- Summary statistics: median, 95th percentile and maximum of within-row spread per vehicle.
- Primary stratification: ten **fixed, half-open 10-point BMS SoC bins** [0,10), [10,20), …, [90,100] with 100 included in last bin.
- Secondary joint SoC-current stratification: fixed current bands **[0,5), [5,10), [10,20) A**. Do not fit current bins to the two files. A bin is comparable only if each recording has **at least 30 usable rows** in the *same* bin; otherwise return a null comparison and count the available rows.
- No raw row data, calendar timestamps, cell identities, plots of exact cell time series, source VINs or unredacted asset IDs will be committed. Only aggregate statistics, provenance digests and the preregistration.
- No uncertainty interval or inferential significance test: repeated source rows are autocorrelated and **n=2 physical cars**. A 100k-row file is not a 100k-vehicle cohort.

## Interpretation restrictions

A median difference in a matched SoC bin describes the published measurements but cannot isolate the effect of the defect. Current, BMS SoC calibration, temperature, pack age and charge duration may differ. If no SoC+current bins are comparable, report **not comparable** instead of a current-controlled effect.

The cited paper reports a **defective cell and early voltage-window cutoff**, but no independently verified repair record or future pre-onset timestamp. It states full-standard-voltage-window SOH is unsuitable for this specimen; never map `SOC` or integrated `Q` to true reference SOH or claim HealthCar predicts that cell failure.

## Execution after freezing

```bash
python scripts/compare_bilfinger_id3_pair.py \
  --archive /path/to/original_mediaTUM_public_release.zip \
  --output /path/to/NEW_aggregate_only_pair_report.json
python -m pytest -q tests/test_bilfinger_id3_pair.py
```

The source ZIP is retrieved only from the public release and checked against **all 29 publisher member SHA-512 values**. A dynamically re-packed outer Nextcloud ZIP has no stable container SHA; source member integrity is the reproducible pin.

**Result decision regardless of the observed difference:** `battery_g6_accepted=false`. A useful positive case study can motivate a future independently sourced cohort and frozen prospective diagnostic features; it cannot independently establish recall/FPR or capacity/SOH MAE.
