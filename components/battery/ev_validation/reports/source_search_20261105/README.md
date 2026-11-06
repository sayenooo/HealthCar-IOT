# Dated battery fault data search | 5 November 2026

The brand2 full-history study left five known anomaly cases undetected. Testing whether a transient precedes an actual battery incident requires a stable vehicle key, aligned pre-event BMS readings, an independently recorded event time or bounded interval, and comparable controls with documented follow-up. The time a charger stopped and the time a technician entered a report can differ from the physical event. This search yielded an academic data request and two catalogue leads. Eligibility for an external test is still open.

| Source | What was verified | Decision for HealthCar |
|---|---|---|
| [Yu et al., Journal of Energy Storage](https://doi.org/10.1016/j.est.2024.115194) | The original study describes a vehicle-monitoring platform, nominal 10-second telemetry, and separate examples of confirmed fire, suspected thermal runaway and normal operation. | Request sent on 5 November 2026 for relative event times, supporting evidence, comparable controls and an academic access route. Raw files and redistribution permission were not obtained. |
| [NBSDC, Beijing Institute of Technology, 新能源汽车热失控事故数据](https://nbsdc.cn/general/dataSetHome?searchKey=新能源汽车热失控事故数据) | Catalogue describes 443 MB from five in-service vehicles with alarms or incidents, including battery data and safety alarms. Supplied by a bus manufacturer. Vehicle class, event/alert distinctions, join keys and follow-up require file-level verification. | Potential small incident case series. The public catalogue lookup did not return raw files here. Request the dictionary and event index before scoring. |
| [NBSDC, CATARC, 电动汽车事故分析数据](https://nbsdc.cn/general/dataDetail?id=683de7a7195d261233189258&type=1) | Public file inventory verified for CSTR 16666.11.nbsdc.eaGSFbvv. Nine spreadsheets and one data description document, 228.86 MB in total. | Prioritize the data description for a feasibility check. Event confirmation, passenger-car identity and controls remain unresolved. See the inventory below. |
| [Shenzhen charging, release 3](https://data.mendeley.com/datasets/c7gg94tmvz/3) | Downloaded the longer-than-30-minute workbook and verified its published SHA-256. All eight worksheet headers use the same 16 fields. Identifiers represent rows and charging transactions. Time fields represent session start and sampling time. Temperature fields describe the charging gun. The publisher combines engineering-reported faults and hot station disconnects in one binary label. | Usable for a separate session-level study. An EV key, a cause-specific event table, cell voltage extrema and pack temperatures are needed to replay the current battery detector and evaluate confirmed incidents. |
| [Chinese fleet maintenance, release 1](https://data.mendeley.com/datasets/r98g7g6k5t/1) | Verified the two source CSV hashes and read both tables. They contain 29,431 discrete events and 936 vehicles. All 47 vehicles marked electric are classified as electric goods vehicles. Event records carry an occurrence date and summary variables. | No corresponding series of pack and cell measurements in the release inventory. Mixing these events with another fleet would break vehicle identity. |
| [Wei Xiong, release 1](https://data.mendeley.com/datasets/b9tryr388p/1) | The public file listing has 14 entries comprising scripts, a README and model files. | No identified source telemetry/event table in this inventory. |
| [Changan / IVST](https://ivstskl.changan.com.cn/?p=2697) | Provider describes longitudinal telemetry on 300 vehicles with the relevant pack, cell and temperature signals. The published field dictionary does not identify confirmed incident times. | Candidate for feature compatibility. Request linked outcomes before using for fault detection. |
| [Li, Zenodo v3](https://zenodo.org/records/23980122) | Version 3, published 5 November 2026, now provides an open archive. Download and checksum verified on 6 November. Earlier v1/v2 pages remain restricted. | 3,407 voltage snapshots and matching label files are available. Vehicle linkage, passenger-car provenance and input compatibility require clarification. See the follow-up below. |

## CATARC file inventory

The [public directory](https://nbsdc.cn/api/general/v1/getFileTree?dataId=683de7a7195d261233189258&pid=1&pageOffset=0&pageSize=12) lists the following files under record 2021YFB2501502-006. Folder and file names establish what is listed. The portal's file download flow requires sign-in. This review did not inspect workbook contents.

| Scenario folder | Files listed (translated from Chinese) |
|---|---|
| External short circuit | Previous power-on and last power-on (two workbooks) |
| Electrical abuse, fast charging | Seven days of remote vehicle monitoring |
| Mechanical abuse, global deformation | Data 3 and three vehicle-operation workbooks |
| Separator rupture | Data 4 |
| Thermal abuse, overheating | Data around a level-three alarm, 30 seconds before and after |

The tenth file is the root-level data description, `数据说明文件-6.docx`. Start there to identify whether these are passenger vehicles in service or controlled tests, how the event was confirmed and how its time aligns with the vehicle clock. The thermal workbook's filename is anchored to an alarm. Using that alarm as the event would measure agreement with the onboard monitor. The fast-charging workbook's title refers to seven days, so verify actual coverage and sampling per file before using the catalogue's ten-minute description. No dedicated event-free control is identifiable by filename. Obtain a comparable control and documented follow-up before measuring false alerts.

## Recheck the file findings

Use the publisher's versioned Mendeley inventories at `https://data.mendeley.com/public-api/datasets/{dataset}/files?folder_id=root&version={version}`. Compare downloaded bytes to the `content_details.sha256_hash` value before examining the data. The companion JSON records hashes, actual headers, and vehicle counts from the verified files. It contains aggregate metadata only.

## What would unlock the test

Obtain the smallest anonymous example first: one confirmed event, pre-event pack measurements and one comparable vehicle with documented event-free follow-up. Minutes relative to an adjudicated event suffice if the clocks are aligned. Keep suspected events separate. Use this example only to check units, timing, coverage and file linkage. Reserve different physical vehicles for a final test, lock the model and thresholds, and measure recall per incident vehicle, warning lead time and false alerts on control vehicles. A two-vehicle example can establish feasibility only.

[Academic request text](REQUEST_EN.md) · [Previous paired model comparison](../experiments/20261105_brand2_full_history/REPORT.md)


## Free-access follow-up on 6 November 2026

The user reports that CATARC registration requires a Chinese telephone number and that a friend reported paid access. The fee was not independently verified. CATARC is deferred while free sources are assessed.

### Li v3 downloaded and inspected

[Zenodo record](https://zenodo.org/records/23980122) · [Versioned archive](https://zenodo.org/records/23980122/files/Data%20%26%20Code.rar?download=1) · [Authors' preprint](https://arxiv.org/abs/2608.10825)

The 20,779,637-byte archive downloaded successfully without authentication or payment. Its MD5 is `33d92788aa81eb78b5184a106140ad02`, matching Zenodo. Its SHA-256 is `10608cb216a5b560d233b76d918217f63ae28c85c491c01a3ba37a80388026e3`. The record specifies CC BY 4.0.

The archive contains 3,407 CSVs in Data and 3,407 corresponding CSVs in Label, numbered 0 through 3406 without gaps. Every data CSV has 50 rows and 14 voltage columns. Every label CSV has 14 values after its header. All 2,384,900 voltage values are finite, with stored range 3554–4202. No two data CSVs have identical SHA-256 hashes. These checks establish file consistency only.

The label values are 0 through 4. Their counts across 47,698 cell positions are 44,802, 1,659, 426, 503 and 308 respectively. Numeric code meanings require explicit confirmation. The README describes excessive inconsistency, abnormal self-discharge, abnormal capacity degradation and internal short circuit. It reports 3,408 segments, whereas the archive contains 3,407. That discrepancy needs clarification.

The authors describe 99 in-service EVs. Supplementary Note 1 describes 14-series packs and explicitly withholds vehicle applications. Passenger-car provenance therefore remains unresolved. The CSVs expose voltage snapshots with matching cell-position label vectors. Their headers and the archive inventory provide no segment-to-vehicle mapping, event times, operating-mode mapping, pack current, SOC or temperature series.

The current HealthCar input contract uses pack voltage, current, SOC, cell-voltage extrema and temperature extrema, with features aggregated per vehicle. Direct replay of v11 on these voltage-only CSVs is blocked by missing inputs and grouping. A voltage-only study would require its own declared model and evaluation scope. Randomly splitting snapshots would not establish a test on unseen vehicles. Cross-release physical-vehicle independence from NC2023 also remains unresolved.

Next information needed from the authors

- A segment-to-anonymous-vehicle index and passenger-car confirmation.
- Numeric label definitions and confirmation that label rows correspond to voltage columns.
- Voltage units, sampling interval, operating mode and preprocessing details.
- An explanation of the 3,408 versus 3,407 count.
- Cross-release overlap information and compatible current, SOC and temperature data if available.

No request to these authors was sent during this follow-up. No model predictions or acceptance scores were produced.

### Other leads screened

| Source | Verified access or provenance | HealthCar decision |
|---|---|---|
| [CH-BatteryGen](https://github.com/CH-BatteryGen/dataset-warehouse) | Authors publish a release and explicitly describe AI-generated data calibrated using real EV operations. | Candidate for synthetic robustness experiments. Real passenger-car external validation requires measured vehicles. |
| [Xie, Zenodo 18328701](https://zenodo.org/records/18328701) | Public record offers a 155.9 MB archive and an accessible README describing device voltage series and derived features. [The authors' lab](https://dib-lab.com/resources/) identifies a commercial battery-swapping source. Full archive was not inspected. | Vehicle application, input channels and independently confirmed labels require verification before admission. |
| [MATLAB EV fault dataset](https://data.mendeley.com/datasets/t42ynjk936/2) | Publisher states that the datasets were developed through MATLAB battery modelling. | Candidate for simulation exercises only. |
| [DTI/QAS/GIS](https://zenodo.org/records/10656500) | Existing source audit already identified DTI input-layout, scaling and physical-identity uncertainties. | Use the existing clarification checklist before further model work. |

The immediate result is a newly accessible, verified voltage dataset with specific compatibility gaps. A complete independent passenger-EV acceptance dataset remains outstanding.
