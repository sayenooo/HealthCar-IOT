# G6 source screening — Xie et al. open swappable-pack field pilot

**12 November 2026. Status: source QA candidate only. NOT passenger-EV fault-validation acceptance.**

## Primary source and independent secondary audit

- Original open deposit: https://zenodo.org/records/18328701 (Xie et al., 21 January 2026; dataset archive `DataForPub.rar`, 155.9 MB; published MD5 `321f9cef9bba62d00a9092a40c089977`).
- Study: *Realistic Multi-Fault Diagnostics of Millions-Scale Li-ion Batteries with Rapid Unsupervised Learning*, doi:10.1016/j.xcrp.2026.103154.
- The [Public Battery Field Data](https://github.com/Astrolabe-Analytics/public-battery-field-data) catalogue provides an independent loader and [Xie source-specific schema audit](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/xie_SCHEMA.md). **The findings below are the original publication's / catalogue's description unless marked as our own verification.** We have not assumed third-party analysis is a re-run in this repository.

### Distinct dataset sections

| Partition | Released content | Interpretation |
|---|---|---|
| `predefinedDataset/data/` | One raw voltage/time CSV per pilot device; catalogue lists **271** files | Selected field packs; only part with raw device-level longitudinal records |
| `predefinedDataset/processedData/` | Device- and cell-level labels/features | Engineers/laboratory-recalled-pack label provenance, potentially multiple classes per pack |
| `fullDataset/` | Derived features for **131,269** devices | Not 131,269 raw BMS time series or independent confirmed real-world faults |

Catalogue notes about the **selected 271-device pilot**: **188 normal-only packs and 83 with at least one non-normal code**; 291 label-table rows (18 multi-labeled devices). The pilot was selected to overrepresent abnormal cases. Never report 83/271 as a physical fleet failure rate.

Label codes from published analysis code: `1` micro-short circuit, `2` low capacity, `3` high SoC, `4` low SoC, `5` normal. **High/low SoC are relative within-pack imbalances, not proven hardware defects.**

Pilot physical domain: swappable LFP packs of a battery swapping provider (16–20 cells each). This is **not established to be passenger EV telemetry**, and cannot stand in for the NC2023/Road EV pack population. The source does not establish independent subject overlap with the original HealthCar training sets.

Important measurement limitations (catalogue's observed findings, **not yet reverified in HealthCar**):

- Irregular cloud sampling; reported hundreds-to-thousands-of-seconds gaps, not a reliable uniform 10 s sequence.
- `dateTime` epoch milliseconds; timezone provenance not explicitly stated.
- Raw cell voltages reported in mV; cell columns may be zero/empty, with some out-of-range values.
- Current sign and temperature units are inferred by catalogue, not guaranteed by primary documentation.
- Pilot labels include engineer judgments or laboratory testing after recall; prospective detection timing and independent external service labels are **not** established.

## Reproducible local safety audit

Download the original **open** Zenodo RAR through the source's own public link (do not upload it to GitHub). Verify its original MD5 using the publisher's record. In a local Python 3.11+ environment with libarchive installed:

```bash
python -m pip install libarchive-c
python scripts/audit_xie_swap_pack.py \
  --archive /path/to/original/DataForPub.rar \
  --output /path/to/new-metadata-only-xie-report.json
python -m pytest -q tests/test_xie_swap_pack.py
```

The script verifies original archive MD5, reads bounded copies of the pilot CSV members *without extracting source files*, counts per-device label classes, duplicates and source pairing, and counts timing/voltage-quality issues. It writes a **small aggregate JSON only**, never identifiers or raw signals, and refuses output inside the raw source directory. Member sizes are bounded. A SHA-256 of the original archive is recorded.

Even successful `PILOT_METADATA_QC` status means **source structure and labeling consistency**, not:
- Healthy/faulty vehicle diagnosis or fault probability.
- Independent passenger-EV validation or portability of the existing Battery A model.
- Future fault warning at a predeclared horizon or an unbiased fleet prevalence.
- Independent capacity SOH forecasts or Battery B reference measurements.

## Cross-dataset independence warning — EVBattery versus NC2023

The curator's [EVBattery schema analysis](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/evbattery_SCHEMA.md) reports that **49 devices of the EVBattery `battery_dataset3` source match the NC2023 `zhang2023` brand2 fleet** one-to-one based on charging snippets. EVBattery therefore **cannot simply be declared an independent whole-dataset holdout** for HealthCar's NC2023 study. Its other archives would require an explicit non-overlap and label-provenance audit first.

Separate labelled 515-EV [Cao et al. Zenodo](https://zenodo.org/records/10656500) data are open but about **38 GB**, and the project's earlier DTI review may have investigated part of that source; do not declare independence from the historical NC2023, DTI or other development inputs without source traceability.

## Next scientific decisions

- [ ] Confirm source metadata and licence/use details directly from the public record; do not assume code license grants rights to every data artifact.
- [ ] Reproduce the pilot aggregate report from the MD5-pinned original Xie RAR.
- [ ] Investigate engineering label adjudication times, fault onset definitions, and whether negative packs were truly confirmed fault-free.
- [ ] Determine whether the *frozen* HealthCar feature contract could even be meaningfully mapped to sparse swappable packs; no out-of-domain accuracy claim without a predeclared transfer protocol.
- [ ] Preserve the separate <https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/6> gate for **physical passenger-EV** independent acceptance; source audit is auxiliary.

**Status decision: NOT ACCEPTED for G6 independent passenger-EV diagnosis.** Research-only source audit may proceed without opening the Changan restricted sample or introducing simulated faults.
