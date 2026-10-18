# Data manifest and provenance

## Real capacity series - already included

`processed/nasa_capacity.csv` contains **636 observations from four physical 18650 lab cells**: B0005, B0006, B0007, B0018. The field `capacity_ah` is measured, not synthetic; values were transferred from a publicly accessible third-party extraction and rounded to six decimal places. This derived copy **does not contain voltage, current, temperature, impedance, or verified failure events**. Cycle numbers are *discharge-cycle indices*, not kilometers, calendar days, or real EV charge events.

Primary research data: Saha, B. and Goebel, K. (2007). Battery Data Set. NASA PCoE, NASA Ames. Download: <https://phm-datasets.s3.amazonaws.com/NASA/5.+Battery+Data+Set.zip> (linked at official <https://www.nasa.gov/intelligent-systems-division/discovery-and-systems-health/pcoe/pcoe-data-set-repository/>).

Secondary extraction used for the first runnable experiment: <https://github.com/amirhossein-sadeghi2003/battery-health-forecasting-baselines/blob/main/data/processed/discharge_capacity.csv>. Referenced upstream blob SHA `adc395fdf25c6fa1b911535dc0ffc1c2a10e589e`. The dataset table was transformed into compact integer micro-ampere-hour values and decoded by `scripts/prepare_research_sample.py` to recreate `processed/nasa_capacity.csv`.

To recover exact unrounded values and full time-series sensor readings, acquire official NASA MAT files and run `scripts/extract_nasa_mat.py`. The extraction script is offered but was not independently executed against the original MAT files here.

## Real automotive source - identified, not yet integrated

TUM FTM data: <https://github.com/tumftm/electric-vehicle-uds-dataset> (Schreiber et al., eTransportation 2026, CC BY-NC 4.0), 7 BEVs, UDS/OBD-II field logs. This requires downloading LFS-hosted Parquet, inspecting `value_overview.csv`, selecting actual sensor channels and performing an appropriate time-series alignment. **No TUM operational data was included in this experiment, and no field-fault accuracy was measured.** Before calling `run_monitoring.py` on that source, a proper mapping and unit audit must be completed. No invented error labels may be assigned to unlabeled logs.

## Synthetic engineering fixture

`demo/synthetic_ev_telemetry.csv` is deliberately artificial and includes four injected spikes, with the ground-truth fixture flag `injected_demo_anomaly`. It is **not scientific evidence** of real vehicle-fault detection. Generated deterministically in `src/healthcar/monitoring.py`, random seed 2026. It is useful only for validation of the I/O contract and alert flow.

## Real telemetry input contract (not yet validated on actual field data)

| Column | Expected unit | Notes |
|---|---|---|
| timestamp | ISO8601 UTC | one time per vehicle; approximate uniform cadence for first-difference model |
| vehicle_id | string | pseudonymous identifier |
| pack_voltage_v | volts | traction battery voltage; not AC mains |
| pack_current_a | amperes | specify sign conventions on acquisition |
| pack_temp_c | Celsius | measured pack temperature |
| soc_pct | 0-100 | Battery SoC |
| vehicle_speed_kmh | km/h | nonnegative speed |

This is a conceptual standardized schema. TUM native channels are not assumed to have the same names, units, or sampling frequency.

## Iteration 2: TUM real field-distribution summaries

- `data/field_reference/tum_historical_histogram_statistics.csv`: 49 derived weighted histogram profile statistics (real TUM driving-state JSON histograms, five CUPRA Born + two VW ID.3, seven sensor types). Rounded to 5 decimals for moments and quantiles. Each row carries the first 12 hex digits of the official Git blob SHA; original complete source URLs are regenerated in `results/tum_field/tum_sensor_profiles.csv`.
- **These are real field-data aggregate profiles, NOT chronological vehicle telemetry.** No synthetic values or faults were added. The totals represent authors' histogram weights, not independently validated sample counts.
- Original dataset: https://github.com/TUMFTM/electric-vehicle-uds-dataset ; license **CC BY-NC 4.0**. Cite Schreiber et al. eTransportation (2026), doi:10.1016/j.etran.2025.100518.
- To reconstruct from original sources, extract their data/json/ directory and run `python scripts/analyze_tum_histograms.py --hist-dir data/raw/tum/data/json`.

### Iteration 17 — CALCE CS2 external laboratory capacity (not bundled)

Source: https://github.com/RanitDas21/CALCE_CS2_Battery_SOH_ML/blob/main/CALCE_CS2_cycle_level_dataset.csv ; Git blob 9941f8f388c16e2f67f8c7f0cb9f08ad04ac0dae. The separate CALCE research group provides the original experimental data, but in this iteration the 5,662 author-derived cycle-level records are used. Primary CALCE XLSX files are **not** included, downloaded or reprocessed here. Third-party `discharge_capacity_Ah` has been integrated from the original data by the repository authors. We do not use future-informed `clean_capacity_Ah` nor `capacity_spike` to filter data. Run `python scripts/run_iteration17_external_calce.py --download` on a network-connected computer to reproduce every issued prediction. The current project includes fully sourced aggregate research outputs from an external connected-source read, not the 5,662-row licensed table itself.

### Iteration 18 — measured laboratory threshold first passage

No new external dataset is required. `data/processed/nasa_capacity.csv` (636 real laboratory observations) and `results/iteration15/REAL_NASA_UNSEEN_CELL/heldout_cell_predictions.csv` (frozen whole-cell-heldout forecasts) fully reproduce the event study. SOH = measured capacity / first measured capacity. First-passage events at illustrative 80% and 75% thresholds are **measured laboratory degradation crossings, not confirmed EV failures**. Data hashes and source/protocol details are saved in `results/iteration18/NASA_EARLY_WARNING/research_protocol.json`.
