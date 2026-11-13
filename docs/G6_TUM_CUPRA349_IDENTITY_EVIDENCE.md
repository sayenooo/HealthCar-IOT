# G6 — TUM CUPRA Born 349 ↔ HealthCar UDS Thermal: evidence register

**13 November 2026 — independent vehicle/pack identity remains UNKNOWN.** The original data downloads and aggregate quality audits already succeeded, but no machine/pack identity crosswalk has been established.

## Primary-source inventory

| Source | Public identity scheme | Relevant fleet description | Source of evidence |
|---|---|---|---|
| [Schreiber et al., TUM electric-vehicle-uds-dataset](https://github.com/TUMFTM/electric-vehicle-uds-dataset/blob/main/README.MD) | `CUP1-CUP5` in raw `data/uds_data/` Parquet names | Five 2022 CUPRA Born, plus two 2020 VW ID.3, net 58 kWh, 108s2p, multi-year operating logs | Authors' repository README |
| [Original HealthCar Thermal source provenance](../reports/tum_bilfinger2025_defect_20261113/README.md) | `CUP2`, `CUP3`, `CUP4`, `CUP5` | Four already-inspected original TUM UDS CUPRA Parquet files, exact SHA-256 verified against source manifest | HealthCar pinned original-source artifact and QA |
| [Bilfinger et al. 2025, npj Clean Energy](https://doi.org/10.1038/s44406-025-00010-8) | `Cupra 204`, `213`, `288`, `349`, `397` | Five CUPRA Born in standardized low-power charging tests; the paper's Table 2 reports 12,600 km for CUPRA 349 and uses **part of the registration plate as a published designation** | Original peer-reviewed paper, Table 2 and methods |
| [Original open mediaTUM 1765567](https://mediatum.ub.tum.de/1765567) | `Cupra_Born_349_...feather` | Published charging-session source, author member-level SHA-512 verified | Executed [all-record aggregate QA](../reports/tum_2025_multi_ev_coverage_20261113/README.md) |

The two groups share an institution, a broad vehicle family, 58-kWh 108s2p configuration, and Markus Schreiber as contributor/coauthor. **These facts increase possible overlap risk but DO NOT distinguish physical vehicle identity.** Recording years (UDS 2022–23; charging study around 2024) differ; a vehicle can be measured in both periods, so dates are not proof of distinctness.

### Critically different identity systems

The digits `349` in the Bilfinger paper refer to the paper's published, partial licence-plate-based vehicle designation. **Do NOT infer** `349 == CUP3`, `349 == CUP4`, or any crosswalk from numeric similarity, file order, odometer differences, battery chemistry, count of vehicles, or measured charging behavior. `CUP2-CUP5` are opaque source aliases in a different TUM study.

This report does **not** request or publish VINs, full number plates, GPS histories, serial numbers, hidden institutional database IDs or owner identity. The only needed response is whether `Cupra 349` refers to **the same physical EV and/or same installed battery pack** as any of `CUP1–CUP5` in the public Schreiber UDS release.

## Measurement dictionary is not an identity dictionary

The authors' [UDS `data/value_overview.csv`](https://github.com/TUMFTM/electric-vehicle-uds-dataset/blob/main/data/value_overview.csv) lists these canonical signals:

| UDS source dictionary | Unit | Bilfinger Feather measurement | Limit |
|---|---|---|---|
| `hv_soc` | % | `SOC` | Both BMS state of charge, but definitions/calibration must be confirmed |
| `hv_battery_voltage` | V | `U` | Both pack voltage, but instrument, sampling and state-of-charge windows differ |
| `hv_temp_min`, `hv_temp_max` | °C | `pack_temp_0..18` | **Cannot directly equate min/max extrema to the median of 19 pack probes** |
| `cell_voltage_min`, `cell_voltage_max` | V | `cell_voltage_1..108` | UDS advertised extrema are not the full 108-position Feather vector |
| `cell_c_rate` | 1/h | `I` | C-rate and amperes are not interchangeable without a source-verified capacity and sign convention |

No raw source sensor cross-correlation, timestamps, routes, GPS or equipment fingerprints were used for reidentification. **Similar voltage or charging signatures do not prove the same vehicle, and different signatures do not prove independent vehicles**.

## Current HealthCar G6 decision register

| Question | Answer supported by current original evidence | Required next evidence |
|---|---|---|
| Does CUPRA 349 have original source measurements compatible in 1 SoC×T×I band? | **YES**: 0–10% SoC, 21.5–22°C, 0–5 A, 1,265 versus 6,691 rows, 11 vs 45 300-second blocks | Already documented; this is coverage only |
| Does CUPRA 349 overlap UDS `CUP2-CUP5` physically? | **UNKNOWN** | Author-approved yes/no crosswalk for CUPRA 349 vs UDS CUP1–CUP5, with no private identifiers |
| Is CUPRA 349 known to be free of the target battery fault at measurement and during follow-up? | **UNKNOWN** | Independent diagnosis/repair/service or author-backed normal-outcome definition and relevant dates |
| Is CUPRA 349 a new untouched Battery A evaluation control? | **NOT ESTABLISHED** | Verified non-overlap plus fault-free adjudication, frozen protocol and blind evaluation |
| Can the 1,265 vs 6,691 rows be treated as 7,956 independent EVs? | **NO** | There are two physical vehicles; repeated samples are serially correlated |
| Can a source/alias crosswalk alone prove Battery G6 success? | **NO** | External verified dated fault+control cohort and actual frozen-model metrics |

**Next action:** [unsent English correspondence to the two confirmed original TUM contacts](G6_TUM_AUTHORS_UNSENT_REQUEST.md). Do not send to an invented address and do not claim a reply occurred. Author confirmation could establish *identity*, but not health labels or an independent model score.

**Research status: `POSSIBLE_CROSS_RELEASE_REUSE; IDENTITY_UNRESOLVED; HEALTH_UNVERIFIED; BATTERY_G6_ACCEPTED=FALSE`.**
