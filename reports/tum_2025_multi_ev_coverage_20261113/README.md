# G6 — entire VW/CUPRA original TUM 2025 cohort: real source overlap screening

**Executed:** 13 November 2026; verified official [TUM mediaTUM 1765567 release](https://mediatum.ub.tum.de/1765567) using all **29/29 original publisher SHA-512 checksums**.  
**Result:** ONE additional published-recording coverage candidate, **not one confirmed healthy or independent Battery G6 test EV**.

## Method / identity rules

The [fixed candidate+bin protocol](../../plans/G6_TUM_2025_MULTI_EV_COVERAGE_PROTOCOL_20261113.md) was committed **before the first 10-record original source screen**. A subsequent *reporting-only* code update listed the exact coarse bin(s) matching all source recording candidates, without selecting a favored source or changing thresholds. The original source Feather ZIP is publicly available on mediaTUM; a temporary isolated CI runner read it and wrote only bounded aggregate metadata, without committing or uploading raw records.

The primary anchor is the **one paper-reported defective VW ID.3**. Ten other source recordings were screened **in full original order**, with 108 indexed cell-voltage source column names (schema only), 19 named pack-temperature probes where available, measured BMS `SOC`, `I` and elapsed `time_s`. No cell-spread feature was scored during source screening.

**Physical counts:** The five 2021–24 FTM VW ID.3 recordings belong to **one physical reference VW ID.3**; the five CUPRA files represent five other cars. Thus 10 reference files are **six source-described reference vehicles**, not ten independent EVs. These CUPRA physical IDs have **not** been independently reconciled with HealthCar's older TUM `CUP2-CUP5` Thermal field source (potential development overlap). Source records are not certified fault-free by an independent adjudicator.

Thresholds (frozen before source screening): fixed 10-point SoC bins, **0.5°C bins from −20 to 80°C**, charging-current bands **[0,5), [5,10), [10,20) A**, exact pairwise common temperature support, at least **30 original measured rows per vehicle**, and **5 first-in-300s-block measurements per vehicle** for the thinned sensitivity. No post-hoc signal/threshold tuning was performed.

## All 10 source candidate results

| Reference recording | Real source verdict | SoC×temperature comparable bins | With current band | After fixed 300s thinning |
|---|---|---:|---:|---:|
| ID.3 FTM 2021 | **Schema blocked:** missing named pack-temperature probes | — | — | — |
| ID.3 FTM 2023 | **Schema blocked:** missing named pack-temperature probes | — | — | — |
| ID.3 FTM 2024 | Same-temperature region, **no shared SoC×temp bins** | 0 | 0 | 0 |
| ID.3 FTM 2024 balanced | **No common temperature range** | 0 | 0 | 0 |
| ID.3 FTM 2024 imbalanced | **No common temperature range** | 0 | 0 | 0 |
| CUPRA Born 204 | **No common temperature range** | 0 | 0 | 0 |
| CUPRA Born 213 | Common temperature range, **no shared SoC×temp bins** | 0 | 0 | 0 |
| CUPRA Born 288 | Common temperature range, **no shared SoC×temp bins** | 0 | 0 | 0 |
| **CUPRA Born 349** | **ONE SOURCE COVERAGE CANDIDATE** | **1** | **1** | **1** |
| CUPRA Born 397 | Common temperature range, **no shared SoC×temp bins** | 0 | 0 | 0 |

All seven physical vehicle groups described in the release are counted at the physical vehicle level (anchor GB, VW ID.3 FTM, and five CUPRA), though no individual VINs or pack serials were inspected.

## The *one* matching joint source-support cell (not health labels)

In a **predefined**, non-selected **BMS SoC [0,10)%**, **median pack-probe temperature [21.5,22.0)°C**, **charging current [0,5) A** source band:

| | Paper-labelled defective VW ID.3 | CUPRA Born 349, health unverified |
|---|---:|---:|
| Original finite, source-quality eligible rows | **1,265** | **6,691** |
| First eligible row per original 300-second block | **11 blocks** | **45 blocks** |

Both satisfy the preregistered row and thinned-block coverage floors. The *physical* role is one distinct CUPRA versus the ID.3 anchor; there is **no verified negative battery health label**, no proof of independence from prior HealthCar TUM Thermal research exposure, and no blindly evaluated or frozen HealthCar fault detector. Since the source includes different car models, even matching these three bands does **not** control history, age, sensor calibration or OEM model effects.

**No voltage-spread difference was computed or published in this screening**; there was no fault-model scoring or selection of a favorable inferred health result. A later difference study would be explicitly post-discovery and descriptive, with no predictive accuracy claim.

## Why other seemingly relevant data were not substituted

- [Korean AI-Hub autonomous-vehicle fault diagnosis dataset #71347](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=data&currMenu=120&dataSetSn=71347) describes OBD voltage and cell-difference labels in categories normal, warning and fault. Its official application page says **only Korean nationals may apply**. No user application/acceptance was made, and physical pack identity, independent fault dates and raw files were **not** audited.
- [Mendeley EV lithium-ion battery fault dataset v2](https://data.mendeley.com/datasets/t42ynjk936/2) describes MATLAB model-developed fault examples; **synthetic** and excluded as a physical-EV external holdout.
- [Li et al. Zenodo 18505707](https://zenodo.org/records/18505707) lists fault-labeled snapshots but **the current record's files are restricted**. No access was obtained or bypassed.

## G6 scientific decision

**SOURCE-COVERAGE SURVEY: COMPLETED AND REPRODUCIBLE.**  
**TRUE INDEPENDENT EV BATTERY A/B EVALUATION: NOT EVALUABLE.**

We have identified exactly **one measured-support candidate** that warrants closer *source/label/provenance* review. A candidate must not be called **healthy**, a training-independent holdout or a successful fault-diagnostic comparison without original pack identity, independently reviewed labels, and preregistered prospective target/onset definitions. Cross-model feature calibration is also unresolved.

**Follow-up:** (1) ask the TUM authors for a non-identifying crosswalk between CUPRA 349 and old UDS `CUP2-CUP5`, (2) obtain independent vehicle/pack health evidence and source temperature sensor calibration, (3) only then predeclare a new external-cohort protocol; otherwise retain this as feasibility metadata.
