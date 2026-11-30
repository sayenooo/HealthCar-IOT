# M12 — Data and detection: held-out evidence

Consolidation of existing frozen research at revision c36decbf138b13a0ef9880269e1b6c6d14eb0c7f. This is not new training or new physical-vehicle validation. Original models and thresholds are unchanged.

| Task / source | Held-out design | Selected result | Comparator / limitation |
|---|---|---|---|
| BMW pack voltage | Eight whole-trip rotations; separate fit, tuning, calibration, test; 547 scored windows | MAE 1.4196 V; coverage 93.42% | Electrical Ridge 1.1427 V is better; persistence 1.9993 V. No fault labels. |
| NASA laboratory SOH +1 cycle | Four whole cells held out in rotation; 612 origins | Pooled MAE 0.4687 pp | Persistence 0.5660 pp; drift 0.4687 pp. |
| NASA SOH +5 cycles | Same; 596 origins | Pooled MAE 1.2592 pp | Persistence 1.5615 pp; drift 1.1436 pp is better. |
| NASA SOH +10 cycles | Same; 576 origins | Pooled MAE 1.6464 pp | Persistence 2.2872 pp; drift 1.5663 pp is better. |
| Paderborn bearing condition (runtime fusion) | 12 held-out physical bearings; 952 samples | Bearing-balanced macro F1 0.6190; damage recall 0.5166 | Vibration-only F1 0.7479; currents 0.6310. Do not substitute comparison branches for runtime. |
| PRONOSTIA vibration +300 s | Held-out bearings | Mean-bearing log1p RMS MAE 0.04732; coverage 81.82% | Tuned simple baseline 0.04069 is better. Not RUL. |
| IGBT current Vce | Four device holdouts | Mean-device MAE 0.1240 V; coverage 80.9% | Reference 0.1265 V; below 5% gate. |
| IGBT Vce +60 s | Same device holdouts | MAE 0.1234 V; coverage 89.7% | Persistence selected in all folds. Target separation 48–72 s. |
| Thermal monitoring 10 s | Four held-out CUPRA Born; 51,709 snapshots | MAE 0.286 C; coverage 89.3% | Persistence 0.292 C; 2.1% improvement. |
| Thermal +30 s | Same; 46,704 snapshots | MAE 0.366 C | Persistence 0.442 C; 17.2% improvement. |
| Thermal +60 s | Same; 40,227 snapshots | MAE 0.454 C | Persistence 0.614 C; 25.9% improvement. |
| Thermal +120 s | Same; 30,568 snapshots | MAE 0.602 C | Persistence 0.914 C; 34.1% improvement. |
| Charging current +0.1 s | Four group-disjoint controlled-condition folds; 238 recordings | Macro-trial MAE 0.1083 A | Comparator 0.1100 A; 1.54% improvement. |
| Charging termination within 30 min | Chronological test July–December 2021; 155,841 sessions, 92 previously seen stations | Brier 0.08010; ROC-AUC 0.804; AP 0.456 | Station-history baseline Brier 0.09096; 11.94% improvement. Not physical failure. |

Rows distinguish horizons, not task identifiers. Different targets and units cannot be averaged into an overall accuracy.

## False alarms and misses

### Charging: labeled session target, fixed threshold 0.295

| Actual / predicted | Alert | No alert |
|---|---:|---:|
| Target | 7,548 | 10,306 |
| Non-target | 7,237 | 130,750 |

Precision 51.05%; recall 42.28%; F1 0.4625 (rounded); false positive rate = 7237 / 137987 = 5.24%; false discovery rate = 7237 / 14785 = 48.95%; alert rate 9.49%. Most actual target sessions were missed. These are technical termination codes, not physical fault diagnoses. No test-set threshold tuning.

### Paderborn: weighted classification confusion

| Actual / predicted | Healthy | Damaged |
|---|---:|---:|
| Healthy | 4.3810897436 | 1.6189102564 |
| Damaged | 2.9004870130 | 3.0995129870 |

Bearing-balanced classification FPR 26.98%, damage recall 51.66%. Weighted entries are not integer notification counts. The 80 notifications cannot establish notification FPR.

### Other tasks: alert burden, not verified false alarm rates

BMW: 36 review windows, 23 episodes, 6 notifications, 3.95 notifications per scored hour. IGBT: 16 notifications; one device exceeded tuning budget. Thermal: 206 notifications. These are not verified false alarms. NASA, PRONOSTIA and continuous signal forecasting do not supply verified physical fault labels. No aggregate physical-failure precision or FPR is available.

## Reproduce the arithmetic

From repository root:

    python -m iot.course_metrics
    python -m unittest discover -s iot/tests -p test_course_metrics.py -v

The script derives Motor metrics from the preserved CSV and Charging metrics from the archived report's confusion counts. It does not rescore original predictions. Regression MAE is reported as published; RMSE for all tasks has not been consolidated and is not fabricated.

## Sources

- [BMW monitoring protocol](../components/battery/results/monitoring_protocol.json), [summary](../components/battery/results/monitoring_summary.json).
- [NASA held-out protocol](../components/battery/results/nasa_unseen_cells/protocol.json), [horizon results](../components/battery/results/nasa_unseen_cells/summary_by_horizon.csv).
- [Motor results](../components/motor/results/models/decision_summary.json), [fusion confusion](../components/motor/results/models/A_fusion_bearing_balanced_confusion.csv).
- [Inverter archived report](../components/inverter/evidence/research_report_ru.md).
- [Thermal archived report](../components/thermal/evidence/research_report_ru.md).
- [Charging report](../components/charging/evidence/research_report_ru.md), [current monitoring protocol](../components/charging/monitoring_protocol.json).
- [Integration acceptance](FULL_ACCEPTANCE_2026-11-28.md): coverage and parity, not detection accuracy.

Open gates: archive-backed live course loop, formal classroom contract, and manual UI acceptance. Scientific limitations (missing field labels, small cohorts, known stations) remain.
