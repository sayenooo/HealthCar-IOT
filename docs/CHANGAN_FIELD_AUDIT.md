# G6 research gate — Changan/IVST field-data audit
**Updated:** 12 November 2026  
**Disposition:** Metadata/schema candidate only; no independent EV acceptance.

## Primary provenance

- [Official dataset](https://ivstskl.changan.com.cn/?p=2697) — IVST/Changan describes measurements from 300 fleet EVs operated 0.5–4 years (roughly 850 million frames, nominal 10 s sampling, 581 GB uncompressed / 72 GB compressed). These are **publisher-reported** figures, not findings from our own CSV scan.
- [Official terms](https://ivstskl.changan.com.cn/?p=2758) — CC BY-NC-SA 4.0 is referenced, **plus additional contractual conditions** prioritizing research-only use and prohibiting unauthorized sharing or commercial service usage. Researchers must independently review/accept applicable terms before downloading or using protected data. Neither the script nor this audit submits any agreement.
- [2025 Nature Communications paper](https://doi.org/10.1038/s41467-025-56485-7) — multi-modal SOH methodology. The article and publisher dataset page are *not* evidence of dated fault-service outcomes.
- [Authors' public GitHub sample](https://github.com/HoraceLiu1010/Multi-modal-SOH-estimation-framework) — README explicitly identifies its `EV_feild_data_sample` as **one EV**, split across six RAR files; `Source Data & Code` contains figure-support CSVs. These are not a 300-EV held-out test set. The README says the OEM/battery-supplier OCV table is not disclosed.

**Access limitation:** The actual EV field CSV contents, fleet identifiers, SOH reference labels and independent fault annotations have **not** been audited by HealthCar as of this checkpoint. No agreement was accepted or personal access form submitted on the owner's behalf.

## Research task decisions

| Task | Decision | Why |
|---|---|---|
| Battery A: anomaly / fault validation | **BLOCKED** | No confirmed, timestamped battery fault/service outcome labels or negative-control protocol; do not fabricate labels from outlier thresholds |
| Battery B: capacity / SOH evaluation | **CANDIDATE** | Real EV telemetry may support future research, but reference target, OCV/SoC mapping, verified VIN/pack independence and causal labels are not yet established |
| Motor / Inverter / Thermal / Charging | **NOT TARGETED** | Changan's currently published list is BMS-centered and cannot certify the other four fault components |

The target for Battery B would have to be a **future** capacity/SOH measure with a precisely defined origin, horizon and physical units. In particular, an instantaneous SoC value is not measured SOH, and retrospective partially charged capacity is not automatically an independently verified true remaining lifetime.

## Published candidate fields

From the IVST publisher page: `terminaltime`, `soc`, `speed`, `totalodometer`, `chargestatus`, `totalvoltage`, `totalcurrent`, `minvoltagebattery`, `maxvoltagebattery`, `mintemperaturevalue`, `maxtemperaturevalue`, `batteryvoltage`, `probetemperatures`. The page text also contains an occasional typographical space in the odometer field; the script does **not** silently reinterpret units.

## Run a safe local *schema-only* QC audit

After acquiring access under the applicable publisher terms and extracting a real CSV **locally**:

```bash
python scripts/audit_changan_field_csv.py \
  --input /path/to/authorized/source.csv \
  --output /path/to/new_schema_audit.json \
  --max-rows 25000
```

Repeat `--input` to check additional local CSVs. The command:
- Reads a bounded prefix per file, checks canonical field presence, missing values, nonfinite numeric data, negative speed/odometer, and SoC range.
- Keeps source data unchanged. Refuses output overwrite and duplicate input paths.
- Does **not** export VINs or original filenames; it records only a filename token and aggregate count of populated potential ID values.
- Returns `SCHEMA_ONLY`, `SCHEMA_INCOMPLETE` or `QUALITY_ISSUES`. Even `SCHEMA_ONLY` is **not** scientific validation.
- Does **not** access network, reconstruct SOH, fit models, score faults, certify assets as distinct, or write source telemetry to GitHub.

## Prepared research follow-through

- [Battery external evaluation preregistration — DRAFT](../plans/BATTERY_G6_EXTERNAL_VALIDATION_PROTOCOL_DRAFT.md) separates genuinely confirmed Battery A faults from Battery B independently measured SOH/capacity. No independent EV test has been opened, no new metric is asserted, and the source-specific details must be frozen before evaluation.
- [IVST sample access guide and unsent inquiry](IVST_SAMPLE_ACCESS_GUIDE.md) lists the official form, applicable terms, sample-use wording and missing scientific metadata to request. The researcher must independently accept the terms; nothing was submitted.
- Large embedded voltage/probe CSV values are handled by a bounded parser field-size limit, and empty headers are rejected rather than silently repaired.

## Acceptance sequence (not yet executed)

- [x] Source publisher and dataset schema documented from official pages
- [x] Author repository's one-EV sample scope documented
- [x] Local privacy-conscious CSV QC utility and synthetic tests written
- [ ] Researcher independently accepts provider terms and obtains authorized sample
- [ ] Inspect actual CSV and produce *metadata-only* audit output
- [ ] Establish immutable source digest, unit mapping, timestamp basis, per-cell array format, sensor completeness, VIN/pack linkage, vehicle replacements and cohort overlap
- [ ] Obtain independent measured or methodologically valid reference SOH at defined times; classify training/dev/test groups by **physical** EV and pack
- [ ] Freeze causal training-only preprocessing, baselines and held-out tests before first independent cohort assessment
- [ ] For Battery A specifically: obtain independently corroborated dated fault/service labels **and** matched normal controls, or leave the independent fault gate blocked

## Non-claims

This checkpoint produces **no** new Battery accuracy, recall, false-positive rate, MAE or RUL result. It must not override the v11 NC2023 known-dataset failure or the existing scoped INL capacity evidence. It does not close G6 or mark any new real EV as accepted.
