# G6 TUM vehicle-level source-coverage screening — protocol before inspecting other cars

**13 November 2026. Exploratory, post-discovery feasibility screening; NO model evaluation, fault detection validation, independent holdout acceptance or SOH estimate.**

## Fixed source and units

- Source: open, publisher-authored [mediaTUM 1765567](https://mediatum.ub.tum.de/1765567) Bilfinger 2025 archive, 29 original members verified by the included `checksums.sha512`. The public Nextcloud outer ZIP may be dynamically repacked.
- Fault-associated anchor (one physical EV): `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect.feather`, paper-described defective cell. Not an independently dated fault onset.
- Screen **ALL, not a chosen winning subset**, of the 10 other predeclared VW/CUPRA vehicle recordings, not Tesla/Porsche (different cell series-position layout). These are **reference feasibility candidates**, NOT verified healthy negative controls.
- VW reference FTM recordings from 2021, 2023 and 2024 (including 2024 balanced/imbalanced variants) represent **one physical VW ID.3** with multiple recordings, not five independent cars. The five CUPRA Born vehicle IDs 204, 213, 288, 349, 397 are five distinct cars per paper, but their physical identities relative to existing HealthCar Thermal CUP2–CUP5 remain **UNVERIFIED**. Do not claim held-out independence from project development sources.

## Predeclared screening and stop rules

- All source archive members must match the **29/29 publisher SHA-512** before inspection.
- Detect `SOC`, `I`, `time_s`, exactly **108** `cell_voltage_N` column names (schema evidence only), and at least one named `pack_temp_N` channel. The within-row median of *all* named finite pack-temperature probes is the temperature estimate in °C.
- Require finite and in-range BMS SOC [0,100], finite current and all named pack temperatures, finite nonnegative nondecreasing elapsed time. Unavailable/mismatching signals => individual file **SCHEMA_BLOCKED**, never silent replacement or implied availability.
- Reference-vs-anchor common temperature support defined as **intersection of their observed min–max valid temperatures**. If empty, report NO_COMMON_TEMPERATURE_SUPPORT.
- Fixed BMS SoC bins **[0,10),[10,20),..., [90,100]** and **0.5°C temperature bins from −20 to +80°C**. Rows outside exact source-pair temperature support are excluded even if they occupy the same coarse bin.
- Report how many SoC×temperature bins have **≥30 original valid rows in each recording**, and separately how many joint SoC×temperature×current bins also overlap using **fixed charging-current bands [0,5),[5,10),[10,20) A**. Treat negative/discharge currents and currents ≥20 A as outside those bands; do not silently describe them as matched charging. Separately, after deterministic first-valid-row-per-original-300-second-time-block thinning, report how many each of these categories have **≥5 time blocks per recording**. Time-blocks and per-row counts are NOT independent EV sample sizes.
- Report all ten candidate recordings, including zeros, errors and missing/blocked files. Preserve their **predeclared order**. Never rank/select by discrepancy between cell spreads or inspect candidate fault outcomes; we are measuring *coverage feasibility only*.
- Output only coarse source metadata and counts by **public paper aliases**; **no source raw timestamps, voltages, VINs, private identity crosswalk, model scores, fitted thresholds or source files**.
- If one candidate has usable shared support, status **COVERAGE_CANDIDATE_ONLY**, not physical anomaly validation; if not, status **NO_ADMISSIBLE_PAIR_COVERAGE**.
- An unmatched temperature/SoC distribution—even for an otherwise physically distinct CUPRA—is a **nonidentifiability condition**, not a model failure. If temperatures overlap but cells have different chemistry/protocol/pack management, coverage alone cannot make the comparison causal.

## Source disclosure and scientific limitations

The earlier paper-labelled defective VW ID.3 and published reference VW ID.3 have strict 23.1–23.4°C temperature overlap but **zero shared SoC×temperature cells**. This motivates the new source screen (post-discovery, not a blinded test). Screening additional open TUM assets does not provide confirmed fault-free controls or dated failure events. A candidate's usable overlapping measurements could later support a *different, explicitly exploratory* signature description only after evidence review, without claiming any HealthCar Battery A ROC-AUC/recall/FPR or Battery B SOH MAE.

Also screened externally: Korean [AI-Hub dataset 71347](https://aihub.or.kr/aihubdata/data/view.do?aihubDataSe=data&currMenu=120&dataSetSn=71347) describes OBD-based battery voltage fault/caution classes but its official data application says **Korean nationals only**, and the label adjudication plus EV-count independence are unverified. [Mendeley t42ynjk936 v2](https://data.mendeley.com/datasets/t42ynjk936/2) is produced from **MATLAB battery modeling**, so it must **not** be accepted as independent physical-EV fault evidence.

**This is a candidate *source coverage map*, not a confirmation of battery health or a substitute for a genuine independent labeled EV holdout.**
