# G6 — VW ID.3 faulty-cell vs reference vehicle: executed descriptive comparison

**Executed:** 13 November 2026 on the official published [TUM mediaTUM 1765567](https://mediatum.ub.tum.de/1765567) dataset.  
**Study status:** `TWO_ID3_DESCRIPTIVE_MEASUREMENT_COMPARISON_ONLY`; **NO HealthCar model scored; Battery G6 scientific acceptance remains false**.

## Protocol and primary source

- Analysis choices were recorded in [the preregistration](../../plans/G6_BILFINGER_ID3_PAIR_PROTOCOL_20261113.md), committed **before running this paired comparison** (protocol commit `af6bf9ea0090642f26fd86f5947429dfdd2045e7`).
- The actual open TUM release was downloaded to a **temporary isolated GitHub Actions runner**, and all **29/29 publisher-supplied internal SHA-512** members were verified. The share dynamically repacks its outer ZIP, so outer ZIP SHA-256 values are **not** the stable source integrity pin.
- Source files were not uploaded or committed. The job exported only one small JSON report containing aggregate statistics and source member SHA-256.
- Source: Bilfinger et al. (2025), [npj Clean Energy, DOI 10.1038/s44406-025-00010-8](https://doi.org/10.1038/s44406-025-00010-8). The article identifies one VW ID.3 with a **defective cell**; it does not establish independent onset time, a repair receipt or an independently adjudicated negative control.
- Paired source names were fixed before inspection:
  - `VW_ID3_JB_8A_CEE7_GB_2024_cell_defect.feather` — paper-reported faulty cell; SHA-256 `44ea537f46defb9fd6cd8cbe6cbc84a82b69ee3f99a559e337034cfddc1654d3`.
  - `VW_ID3_JB_8A_CEE7_FTM_2024.feather` — **comparison recording, NOT independently certified healthy**; SHA-256 `02a4429eae6626a23dd1c49332b17d268448bc20b0bc1d0837f0bf0a1664288f`.

## Actually observed measurements

| Statistic | Paper-labelled defective VW ID.3 | Published VW ID.3 comparison |
|---|---:|---:|
| Total source rows | **69,408** | **45,331** |
| Valid rows (finite 108 cell voltages / SoC / current / pack voltage) | **69,408** | **45,325** |
| Excluded rows under fixed quality rule | **0** | **6** |
| Measured series-position cell-voltage channels | 108 | 108 |
| Observed BMS SoC range | 2.4–96.0% | 0.0–96.0% |
| Observed pack current range | 2.61–4.10 A | 2.55–4.05 A |
| Global median **max-minus-min cell voltage** | **13 mV** | **10 mV** |
| Global 95th-percentile **max-minus-min cell voltage** | **38 mV** | **16 mV** |
| Global maximum **max-minus-min cell voltage** | 74 mV | 74 mV |
| Global median median-cell-minus-min-cell gap | 8 mV | 7 mV |
| Global median max-cell-minus-median-cell gap | 5 mV | 3 mV |

**Important:** These are per-row descriptive statistics for **two physical EV recordings**, not thousands of independently labelled failure samples. `SOC` is BMS charge state, not SOH. The source's author-integrated `Q` was **not** used in the comparison, and is not independent capacity/SOH ground truth.

### Preregistered 10-percentage-point BMS SoC bins

The table reports median within-row `max(cell_voltage)-min(cell_voltage)` in **millivolts**; positive difference is larger spread in the fault-labelled recording. Each bin met the **≥30 valid rows per arm** preregistered rule. No thresholds, score functions or bin edges were fitted to the observed difference.

| SoC band | Paper defect, median mV | Comparison, median mV | Difference (defect minus comparison), mV |
|---|---:|---:|---:|
| 0–10% | 28 | 9 | **+19** |
| 10–20% | 36 | 12 | **+24** |
| 20–30% | 15 | 5 | **+10** |
| 30–40% | 9 | 7 | +2 |
| 40–50% | 11 | 8 | +3 |
| 50–60% | 16 | 12 | +4 |
| 60–70% | 16 | 10 | +6 |
| 70–80% | 11 | 10 | +1 |
| 80–90% | 12 | 10 | +2 |
| 90–100% | 11 | 10 | +1 |

**10/10 SoC bins were describably comparable**. Because both recordings were observed with current **below 5 A**, all **10/10 predeclared joint SoC+current bins** with enough rows fall into **[0,5) A**, and the within-bin descriptive medians and differences are identical. All joint current bins in [5,10) A and [10,20) A are noncomparable rather than inferred.

The largest observed median differences are at low BMS SoC. This is a **potential, source-conditioned exploratory signature**, not proof that the labelled defect caused the difference. Temperature, pack age/history, cell conditioning and source protocol remain uncontrolled; source rows within a car are strongly correlated.

## Scientific boundaries

1. **No model evaluation:** Frozen HealthCar Battery A anomaly detector was **not run**; no sensitivity, specificity, recall/FPR, AUC/AP, calibrated physical-failure probability, early-warning horizon, or RUL is inferred.
2. **Two cars only:** the paper's fault claim is not a dated event-label series; the comparator is not an independently confirmed healthy vehicle. The observed effect cannot be generalized to a vehicle fleet.
3. **SOH not measured:** the paper explains that the defective cell can stop charging early before completion of the standardized reference voltage window, so do not manufacture a numeric reference SOH from `Q` or `SOC`.
4. **No proven cross-paper independence:** physical crosswalk from this reference VW ID.3 to all other studies and from `CUP2-CUP5` Thermal to other TUM CUPRA numbers remains unverified.
5. **No cherry picking:** the comparison file, current windows, bin sizes, 30-row quality minimum, and signal statistic were committed before the paired run. Negative/null strata are retained.

## Reproduction

```bash
python -m pip install numpy==2.3.5 pandas==2.2.3 pyarrow==26.0.0
python scripts/compare_bilfinger_id3_pair.py \
  --archive /path/to/official_public_mediaTUM_1765567.zip \
  --output /path/to/NEW_aggregate_id3_pair.json
python -m pytest -q tests/test_bilfinger_id3_pair.py
```

The code verifies **all publisher member SHA-512** and emits an aggregate-only JSON. The published original ZIP is not stored in this repository.

**Decision:** **Descriptive two-car source comparison: PASS** for measurement reproducibility. **Battery A external failure-prediction acceptance: NOT EVALUABLE. Battery B external SOH validation: NOT EVALUABLE. G6 remains OPEN.**
