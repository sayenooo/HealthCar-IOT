# G6 physical-source lineage: TUM UDS / Bilfinger vehicle SOH studies

**13 November 2026 — source audit; Battery A/B independent external acceptance: NOT ESTABLISHED.**

## 1. Executed: HealthCar Thermal original inputs (exact bytes)

This result comes from hashing the **original five-component research package** previously pinned in HealthCar, *not* from any model result or the TUM website. The archive `HealthCar_Thermal_Research_Package(2).zip` has SHA-256:
`6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`.

The internal `HealthCar_Thermal/data/source_manifest.json` pins commit `6bac2936e280b2d7f45607e5cb624a18b41b3faa` in [TUMFTM/electric-vehicle-uds-dataset](https://github.com/TUMFTM/electric-vehicle-uds-dataset). Re-hashing actual ZIP member bytes confirmed **4/4** original raw Parquet files, with sizes and provenance URLs exactly matching that source manifest.

| Thermal vehicle alias | Raw Parquet bytes | Verified SHA-256 |
|---|---:|---|
| `CUP2` | 33,653,130 | `e9d8419110ee32a202d1c66c048b850516bf636f587b6ff7401d9cdfcc4f69d2` |
| `CUP3` | 8,814,552 | `38efe95854cfcd4014c4b5d96168e7d3d6a419d1daf7a45468772ee14ba38e26` |
| `CUP4` | 44,228,022 | `258fad717246e0854ecff706d809749e007c636df7eefe023fbf7db0ea504b59` |
| `CUP5` | 29,807,276 | `d3f33e96fd490bbe39bbb7cabd002341a0d289a249e5d5fba3b34235bea1820d` |

**Physical provenance:** all four records belong to the TUM field-operation **CUPRA Born** domain, November 2022–May 2023, as specified in the original Thermal passport. There are no independently adjudicated future fault labels in the Thermal package. The physical crosswalk to the vehicles in the following Bilfinger papers is **unknown**, even though the university and model family match. Hash equivalence within the Thermal archive does *not* prove that two separately published datasets came from distinct cars.

To verify the same ZIP without data export:

```bash
python scripts/verify_tum_thermal_source_provenance.py \
  --archive /path/to/HealthCar_Thermal_Research_Package\(2\).zip \
  --output /path/to/NEW_tum_source_metadata_only.json
```

The script verifies entire source-package hash, each internal member's checksum/size, source URLs and exact pinned repo commit. It outputs metadata only, never the raw sensor data or VIN. Synthetic tests live in `tests/test_tum_thermal_provenance.py`. No test automatically proves cross-paper independence or Battery scientific acceptance.

## 2. Source lineage of Bilfinger 2024/2025/2026

### Papers and official data

| Publication | Official research evidence | Research target and overlap |
|---|---|---|
| Bilfinger et al. 2024, [eTransportation](https://doi.org/10.1016/j.etran.2024.100356) | [mediaTUM 1737452](https://mediatum.ub.tum.de/1737452) and [authors' code](https://github.com/TUMFTM/Battery-Pack-Diagnostics-for-Electric-Vehicles) | Two road EVs and lab-to-pack DVA/ICA comparisons; not independently measured dated failure outcomes |
| Bilfinger et al. 2025, [npj Clean Energy](https://doi.org/10.1038/s44406-025-00010-8) | [mediaTUM 1765567](https://mediatum.ub.tum.de/1765567), [authors' code](https://github.com/TUMFTM/nature_soh) | Twelve real EVs (VW ID.3, five CUPRA Born, Porsche Taycan, Tesla Model 3 / Model Y), **17 vehicle recordings** and four lab files in the released archive, per an independent curator's inspected manifest |
| Bilfinger et al. 2026, [eTransportation](https://doi.org/10.1016/j.etran.2026.100589) | [mediaTUM 1840112](https://mediatum.ub.tum.de/1840112), [authors' code](https://github.com/TUMFTM/EV_DVA_robustness) | Seven physical EVs (five CUPRA, one VW ID.3, one Tesla Model 3) and **22 vehicle recordings** in release; repeated charges within vehicle, not 22 EVs |

**Observed/reported cross-release reuse:** the independent [public-battery-field-data curator's 2025 schema](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/bilfinger2025_SCHEMA.md) records exact reused charging files from Bilfinger 2024 and vehicle links to the 2026 dataset. The [2026 schema](https://github.com/Astrolabe-Analytics/public-battery-field-data/blob/main/fielddata/loaders/bilfinger2026_SCHEMA.md) reports byte/content-identical recordings of the prior VW ID.3 and Tesla Model 3. These are **secondary reproductions** we have not re-run with their 2024/2025/2026 full archives in HealthCar. Multiple research papers or files therefore must not be counted as new independent cars.

**Important unresolved relation to Thermal:** the four HealthCar UDS aliases `CUP2-CUP5` and Bilfinger's published CUPRA numbers `204, 213, 288, 349, 397` are different identification systems. **Do not equate or distinguish them without an author crosswalk or physical VIN/pack proof.** For conservative G6 evaluation, classify all CUPRA records as **potential cross-source overlap** until adjudicated. This is not a declaration that they are definitely the same vehicles.

## 3. One concrete fault-associated vehicle is available in the 2025 paper

The original 2025 npj Clean Energy paper explicitly states that the **second VW ID.3 had a defective cell** limiting pack performance, and explains why its voltage cutoffs terminate the proposed standardized measurement early (Fig. 4d). The source archive's publicly documented file name is `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect` (curator's archive inventory, **not yet independently downloaded here**).

- **Potential role:** a **single positive case study** of cell imbalance/defective-cell effects on charging voltage and early cutoff, alongside matched VW ID.3 records; only after auditing source metadata, pack identity and the paper's operational/repair adjudication.
- **Not established:** when the defect began, whether warnings preceded diagnosis, an independently held-out negative population, or a prospective target horizon. No field RUL, fault probability, sensitivity or false-positive rate can be claimed from this one vehicle.
- **SOH limitation:** the authors explicitly say this defective-cell vehicle may not reach the voltage window required for their standardized SOH procedure. Therefore do **not** fabricate a numeric reference SOH or force a complete-cycle metric on this case.
- The 2025 study also includes two Porsche Taycans and two Tesla Model Ys measured from different physical specimens of the same model. These are interesting **capacity/energy measurement feasibility** candidates, **not yet independent/accepted Battery B SOH ground truth**.

## Newly executed real-data verification (13 November)

The **complete open Bilfinger 2025 source ZIP was downloaded** in an isolated CI environment, and the author's original internal `checksums.sha512` verified **all 29 release members byte-for-byte**. We then actually read the single published defective VW ID.3 Feather: **69,408 rows, 139 columns, 108 cell-voltage channels**, with median/p95/maximum across-cell voltage spread of **0.013 / 0.038 / 0.074 V**. This is raw data QA, not model accuracy. See the full [real source QA evidence](../reports/tum_bilfinger2025_defect_20261113/README.md) and the `scripts/audit_bilfinger2025_defect.py` reproducer.

**Hashing caveat:** mediaTUM's public Nextcloud share dynamically repacks the outer ZIP; downloads of equal byte size did not share ZIP SHA-256. Therefore the publication's 29 **internal** SHA-512 values, rather than a re-packed ZIP SHA, are the source-integrity pin. Raw Feather SHA-256 is separately recorded in the report.

## Executed preregistered VW ID.3 pair comparison (13 November)

A **separate pairwise comparison** was performed on original published `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect.feather` and the **predeclared** `VW_ID3_JB_8A_CEE7_FTM_2024.feather`. [Frozen-in-advance method](../plans/G6_BILFINGER_ID3_PAIR_PROTOCOL_20261113.md) and [full numerical report](../reports/tum_bilfinger2025_id3_pair_20261113/README.md).

- Both Feather inputs came from a ZIP whose **29/29 inner publisher SHA-512 matched**. Neither raw recording was committed.
- Fault case **69,408** usable rows, comparison **45,325** usable rows (6 excluded), both with 108 cell voltage positions.
- Global within-row max-minus-min cell-voltage spread median **13 mV vs 10 mV**; p95 **38 mV vs 16 mV**. These are descriptive **row distributions from two cars**, not independent sample-level predictions.
- Predeclared 10% SoC bins all met the 30-row-per-arm criterion; **10/10** fixed SoC bins and **10/10** SoC+[0,5) A bins could be compared. Largest median gap was **+24 mV at 10–20% SoC** (36 vs 12 mV).
- The comparison is **not** an adjudicated healthy EV; environmental and pack-history confounding remain. No HealthCar model scoring, fault-onset time, RUL or independently measured SOH. **G6 acceptance remains false.**

## Temperature and time sensitivity — follow-up completed (13 November)

After the original SoC-only two-car result, we fixed **5°C pack-temperature bins** and **300-second first-valid-row thinning** in [the follow-up protocol](../plans/G6_TUM_ID3_TEMP_TIME_SENSITIVITY_20261113.md) before viewing the *new* conditioned outcomes. The [actual measured-data report](../reports/tum_bilfinger2025_id3_temp_time_20261113/README.md) confirms both original Feather sources and all **29/29 publisher SHA-512**.

Both VW ID.3 recordings have **19 measured `pack_temp_N` probes**; temperature-median ranges were **21.4–23.4°C** (paper fault-labelled) and **23.1–25.5°C** (comparison). **Only 9 SoC×5°C cells** were comparable, all coarsely [20,25)°C; SoC **50–60% was explicitly NOT comparable** because the cars fell into different 5°C bands. Their **actual temperature ranges overlap only 23.1–23.4°C**, so this is **not proof of matched thermal conditions**. The low-SoC spread difference persisted within the coarse band (+24 mV at 10–20% SoC), and was +24.5 mV after selecting the first sample per elapsed 300-second block (**469 and 522 source time blocks** retained; 10/10 SoC bins comparable). These are still serially correlated observations from **two cars only**, not G6 model results. No independent confirmed healthy comparator, fault onset or physical EV cross-paper identity has been adjudicated.

## Strict 0.5°C shared-temperature follow-up — **NOT COMPARABLE** (13 November)

See the [protocol committed before this rerun](../plans/G6_TUM_ID3_NARROW_TEMP_SUPPORT_20261113.md) and the [actual source report](../reports/tum_bilfinger2025_id3_strict_temp_20261113/README.md). We reverified the original TUM 29/29 inner-source SHA-512 and checked the **exact temperature range shared by both ID.3 recordings: 23.1–23.4°C**.

Inside that temperature range, the fault-labelled ID.3 has **19,931 source rows only at 50–80% SoC** while the reference ID.3 has **7,703 rows only at 0–30% SoC**. Under a preregistered grid of 10 SoC bins × 0.5°C bins, **0/200** meet minimum within-stratum support, and **0/200** pass the fixed five-minute downsampling support requirement.

This is a critical *common-support failure*: the previously observed unadjusted +24 mV cell-spread difference at low SoC **cannot be called temperature-matched or temperature-controlled evidence**. It does not prove the fault-related signal false — it means the paired source cannot answer the temperature-controlled question. **No model result, early warning, healthy negative or external Battery G6 acceptance is established.**

## Full TUM 2025 VW/CUPRA source-coverage screen (13 November)

All **10 preregistered additional VW ID.3 (five repeated recordings of one physical EV) and CUPRA Born (five other physical EVs) records** were inspected for SoC, 0.5°C pack-temperature and fixed charging-current source coverage, after **29/29 original publisher SHA-512 verification**. [Protocol](../plans/G6_TUM_2025_MULTI_EV_COVERAGE_PROTOCOL_20261113.md) and [real aggregate report](../reports/tum_2025_multi_ev_coverage_20261113/README.md).

- Two earlier VW FTM recordings lack matching named pack-temperature channels; three other VW FTM recordings and four CUPRA recordings have no sufficient matched joint SoC–temperature/current cells against the paper-defect ID.3.
- **Exactly one shared-support candidate: CUPRA Born 349**, in BMS SoC **0–10%**, median pack-probe temperature **21.5–22.0°C**, and charging current **0–5 A**. Source counts: **1,265** defective ID.3 rows versus **6,691** CUPRA 349 rows; after one original row per 300-second block: **11 vs 45 blocks**.
- This is only a **measured-support eligibility** fact. CUPRA 349 is **not independently confirmed fault-free**, and its independence from previously accessed HealthCar UDS Thermal CUP2–CUP5 remains **UNVERIFIED**. No voltage-spread difference or HealthCar detector was scored in this screening.
- The complete list of passed/failed sources is retained; five FTM sessions still count as *one* physical VW reference, not five separate controls. **Battery G6 acceptance remains false.**

## Verified first-party metadata; identity still unresolved (13 November)

We examined the original [TUM UDS author README](https://github.com/TUMFTM/electric-vehicle-uds-dataset/blob/main/README.MD) and [public measured-signal dictionary](https://github.com/TUMFTM/electric-vehicle-uds-dataset/blob/main/data/value_overview.csv), together with the [Bilfinger 2025 article](https://doi.org/10.1038/s44406-025-00010-8) and author [nature_soh README](https://github.com/TUMFTM/nature_soh). Both research datasets contain five CUPRA Born (58 kWh, 108s2p); the same researchers contributed. This **increases possible duplicate-vehicle exposure but does not prove overlap**. The Bilfinger paper's published `349` identifier is associated with part of a registration plate, not a translation of `CUP3` or the UDS vehicle ID.

The UDS value dictionary publishes `hv_soc`, `hv_battery_voltage`, `hv_temp_min/hv_temp_max`, `cell_voltage_min/max` and `cell_c_rate`, whereas the low-power Bilfinger Feather has `SOC`, `U`, 19 `pack_temp_N` probes, a 108-position voltage vector and `I`. Similar or different signals/usage histories are **not sufficient to identify a physical car or pack**.

We created the [evidence register](G6_TUM_CUPRA349_IDENTITY_EVIDENCE.md), a [machine-readable fail-closed unresolved identity record](../reports/tum_cupra349_identity_gate_20261113/summary.json), regression tests and an [UNSENT first-party request](G6_TUM_AUTHORS_UNSENT_REQUEST.md) addressed only to contacts whose emails are in the authors' READMEs. **No email was sent; no author answer or source crosswalk has been received.**

**CUPRA 349 remains EXCLUDED from claimed independent Battery G6 evaluation**, despite its one usable SoC/temperature/current measurement band, until the original authors can confirm physical source non-overlap and independent battery health/outcome evidence becomes available.

## 4. Scientific decisions and next actions

| Path | Current action | Status |
|---|---|---|
| Source provenance of HealthCar Thermal `CUP2-CUP5` | 4/4 original SHA-256, archive hash and TUM commit validated locally | **PASS: source bytes only** |
| Cross-paper CUPRA identities | Map alias `CUP2-CUP5` to numbers `204/213/288/349/397` using source documentation, author clarification or non-identifying verifiable pack identities | **BLOCKED** |
| Bilfinger 2025 VW ID.3 defect | Published ZIP **downloaded**, 29/29 original file SHA-512 verified and faulty Feather schema/QC audited, no model scored | **PASS for source QC only; NOT EVALUABLE for Battery A/B** |
| Battery A independent fault test | Get event dates, fault adjudication, pre-event inputs, physically independent normal controls, freeze model/threshold | **NOT EVALUABLE** |
| Battery B independent SOH | Specify compatible reference-capacity method, fixed voltage range, baseline, EV-level holdout groups and no cross-publication overlap | **NOT EVALUABLE** |

**No original model, threshold or published project metric was modified.** Separate Thermal field temperature monitoring remains engineering reproducibility evidence, not external Battery G6 scientific acceptance.

The dataset is open for academic research, but data and code can have different licenses; source rights must be checked per release and no raw data redistributed. The article (2025) explicitly encourages unrestricted academic access to measurements, whereas the TUM UDS repo has **CC BY-NC 4.0**. Cite the original article and the relevant mediaTUM record for any derivative claims.
