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
| [Li, Zenodo v2](https://zenodo.org/records/19006180) | Current record documents labels for individual voltage snapshots and restricted file access. | Snapshot labels alone do not establish the lead time to a confirmed event. |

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
