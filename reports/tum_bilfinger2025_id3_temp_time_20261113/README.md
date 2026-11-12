# G6 — Two VW ID.3 temperature & 5-minute sensitivity audit

**Executed:** 13 November 2026 on the original [Bilfinger 2025 mediaTUM release](https://mediatum.ub.tum.de/1765567).  
**Status:** `EXPLORATORY_TEMPERATURE_AND_TIME_SENSITIVITY_ONLY`. **Battery G6 independent fault or SOH acceptance: FALSE**.

## Method was committed before temperature comparison

The [temperature/time protocol](../../plans/G6_TUM_ID3_TEMP_TIME_SENSITIVITY_20261113.md) was committed as `b6cbf8cbde72b7f7117e74442dd0a8a6e7882c67` **before** the new original-data run. This analysis is **post-discovery exploratory robustness**: the earlier [SoC-only two-car difference](../tum_bilfinger2025_id3_pair_20261113/README.md) was already known. The 5°C temperature bins and five-minute thinning were set in advance for this *follow-up*, not a fresh blind prospective test.

The public TUM ZIP was re-downloaded in an isolated CI job. Its **29/29 publisher member SHA-512 values matched**; the server dynamically repacks the outer ZIP, so no outer-container SHA-256 was used as the stable data identity.

Exact original Feather SHA-256:
- Paper-labelled defective VW ID.3: `44ea537f46defb9fd6cd8cbe6cbc84a82b69ee3f99a559e337034cfddc1654d3`
- Published VW ID.3 reference recording: `02a4429eae6626a23dd1c49332b17d268448bc20b0bc1d0837f0bf0a1664288f`

No source ZIP/Feather, VIN, row-level voltage/time/temperature records, fitted model or source identifiers beyond public specimen file roles were committed. Only aggregate measurements below.

## Source temperature and elapsed-time QC

| Metadata | Defect-labelled car | Reference recording |
|---|---:|---:|
| Total source rows | 69,408 | 45,331 |
| Fully measured rows, including temperature | **69,408** | **45,325** |
| Excluded incomplete rows | 0 | 6 |
| Named `pack_temp_N` measured sensors | **19** | **19** |
| Median-of-pack-probes temperature range (°C) | **21.4–23.4** | **23.1–25.5** |
| Elapsed within-recording time (seconds) | 0–140,681.715 | 19.871–156,556.369 |
| Global spread max−min across 108 cell series positions (median) | **13 mV** | **10 mV** |
| Global spread p95 | **38 mV** | **16 mV** |
| 300-second blocks retained (first eligible source row each) | **469** | **522** |

The **actual temperature ranges overlap only between 23.1°C and 23.4°C**. A common coarse bin [20,25)°C is therefore **not true matched-temperature equivalence**: differences inside that bin can still be driven by temperature, pack history or calibration. `pack_temp_N` are BMS probes, not independently measured core temperatures.

## Fixed SoC × 5°C temperature strata

Predeclared 10-point BMS SoC bins and 5°C temperature bands across −20°C to 80°C. Each reported difference below has **≥30 original valid rows in both vehicles**. A positive difference means a larger median observed max−min cell-voltage spread in the paper-labelled fault case. **Nine SoC × temperature cells** were comparable, all in the coarse [20,25)°C temperature band.

| BMS SoC | Temperature bin | Defect median (mV) | Reference median (mV) | Defect minus reference (mV) |
|---|---|---:|---:|---:|
| 0–10% | 20–25°C | 28 | 9 | **+19** |
| 10–20% | 20–25°C | 36 | 12 | **+24** |
| 20–30% | 20–25°C | 15 | 5 | +10 |
| 30–40% | 20–25°C | 9 | 7 | +2 |
| 40–50% | 20–25°C | 11 | 8 | +3 |
| 50–60% | **NO matched temperature bin** | — | — | **NOT COMPARABLE** |
| 60–70% | 20–25°C | 16 | 9 | +7 |
| 70–80% | 20–25°C | 11 | 10 | +1 |
| 80–90% | 20–25°C | 12 | 10 | +2 |
| 90–100% | 20–25°C | 11 | 10 | +1 |

**Why 50–60% is null:** the defect case had **7,384** rows in [20,25)°C and zero in [25,30)°C, while the comparator had **zero** in [20,25)°C and **4,745** in [25,30)°C. Do not fill the missing comparison or claim thermal adjustment.

## Time-block sensitivity: deterministic 300-second thinning

For each original vehicle timeline, retain only the **first fully usable original measured row** in each non-overlapping [0,300), [300,600), ... second block. Preserve source order; no interpolation or label-derived selection. A bin needs ≥5 time-block representatives in each car. This is a robustness descriptive check, **not** 469 or 522 independent cars.

| BMS SoC | Defect time blocks | Comparator time blocks | Median spread difference (mV) |
|---|---:|---:|---:|
| 0–10% | 35 | 50 | **+20.0** |
| 10–20% | 47 | 52 | **+24.5** |
| 20–30% | 47 | 52 | +10.0 |
| 30–40% | 47 | 52 | +3.0 |
| 40–50% | 48 | 53 | +3.0 |
| 50–60% | 50 | 54 | +4.5 |
| 60–70% | 52 | 56 | +6.0 |
| 70–80% | 55 | 58 | +1.0 |
| 80–90% | 54 | 58 | +1.0 |
| 90–100% | 34 | 37 | +1.0 |

All **10/10** SoC bins met the thinning minimum. The low-SoC difference persists under deterministic thinning, but this cannot prove a defect-specific signal: it is still two auto-correlated vehicle records.

## Scientific decision

- **Good:** Real published measurements, same VW model family, 108 common voltage channels, 19 common temperature sensor channels, verified original source hashes and fixed-analysis reproducibility.
- **Unresolved:** The reference is not independently adjudicated fault-free, the defect onset was not dated, there are only two physical vehicles, and source temperatures have **very limited actual overlap**. Coarse temperature stratification is not causal matching.
- **NOT run:** the frozen HealthCar Battery A detector, independently verified fault-event/control labels, source-blind external cohort scoring, reference SOH/capacity measurements, statistical significance, ROC-AUC, recall/FPR, RUL or prospective alert horizon.
- **Conclusion:** **post-discovery measured-signal robustness observed**, **no external Battery G6 scientific acceptance**. Next step is narrower-temperature eligibility / physically independent vehicle references, *not* a claim that temperature confounding has been eliminated.

## Reproduction

```bash
python scripts/compare_bilfinger_id3_temperature_time.py \
  --archive /path/to/official_mediaTUM_1765567_source.zip \
  --output /path/to/NEW_temperature_time_aggregate.json
python -m pytest -q tests/test_bilfinger_id3_temperature_time.py
```

The read-only script validates the complete publisher 29-member source integrity, never exports source raw telemetry, and always records `battery_g6_accepted=false`.
