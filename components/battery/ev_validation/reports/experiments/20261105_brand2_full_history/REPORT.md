# Brand2 full-history study, 5 November 2026

Using all clean fragments reduced detections from 11/16 to 9/16 in the paired fixed ExtraTrees comparison. Both arms flagged 2/33 normal vehicles. All five shared v11 misses remained below their thresholds. This closes the full-history substitution experiment on the disclosed brand2 cohort. Battery EV Validation remains active.

| Fixed model input | TP / anomalies | FP / normal | Recall | FPR | ROC-AUC | AP |
|---|---:|---:|---:|---:|---:|---:|
| Original archived sample | 11/16 | 2/33 | 68.75% | 6.06% | 0.805 | 0.726 |
| Same sample after QC | 11/16 | 2/33 | 68.75% | 6.06% | 0.804 | 0.726 |
| Full history after identical QC | 9/16 | 2/33 | 56.25% | 6.06% | 0.798 | 0.693 |

The fixed-model legacy arm reproduced all 49 v11 old__et raw scores within 1e-12 and all decisions exactly. The v11 primary selector used multiple candidate families and reached 9/16. The relevant paired baseline for testing coverage here is the cleaned fixed-model sample. Vehicles 243 and 247 lost alerts with full histories. Among normals, 202 stopped alerting and 233 started. Acceptance requires at least 12/16 detections, at most 3/33 false alerts, ROC-AUC ≥0.75 and AP above prevalence (16/49).

## Five vehicles missed by every v11 candidate

| Source EV | Clean selected / full fragments | Descriptive spread finding | Full fragments inside normal FIT current and SOC ranges |
|---|---:|---|---:|
| 215 | 255 / 2,038 | A peak was omitted by sampling | 96.2% |
| 219 | 255 / 1,561 | Sample included a tail hidden by q90 | 93.2% |
| 225 | 256 / 1,229 | Sample included a tail hidden by q90 | 96.5% |
| 239 | 256 / 3,653 | Neither flag | 96.7% |
| 240 | 256 / 1,250 | Neither flag | 98.6% |

The same descriptive criteria flagged omitted peaks in 3/33 normals and pooled tails in 4/33 normals. Among the 11 other anomalies the counts were zero and one. Counts refer to vehicles with any of four spread flags within each category. Full maxima depend on history length. These patterns can guide inspection but supply no case-specific diagnosis.

Operating coverage is the fraction of full clean snippets inside both marginal 1st–99th percentile ranges of mean current and mean SOC among normal FIT snippets in that vehicle's outer fold. It describes two signals and weights each reference snippet equally. Median coverage was 98.4% for normals and 96.9% for other anomalies.

## Data, protocol and verification

The verified archive contained 194,245 snippets for 49 vehicles. The source label table includes EV 230 without signals. Excluding 1,144 inverted-extrema snippets and 239 cross-vehicle duplicate occurrences left 192,862. Among the five shared misses, 17 duplicates were removed for EV 215 and five for EV 219. None of the five lost a fragment to inverted extrema. QC retained all five vehicles. The source labels identify the affected vehicle. The available records lack confirmed fault onset per fragment.

The protocol and implementation were committed before model evaluation at `a6c5edd96bd1fc22db68283a83c0e61f1f92f094`. All 324 legacy features were reconstructed per vehicle and checked against the archived inputs. The primary comparison changed coverage while keeping QC, features, classifier, vehicle assignments, calibration rule and decision threshold procedure fixed. Each arm fitted its own model and numerical thresholds. Per-vehicle decisions, confusion counts, AUC and AP were independently recomputed from the saved scores. The five cases were identified from previously disclosed v11 results. All performance numbers describe development data.

From the battery validation directory, use the pinned requirements and run:

```bash
python scripts/brand2_full_history.py /path/to/battery_brand2.tar.gz /path/to/new_output
```

The script verifies the archive SHA-256, source labels, v11 score/role files, split separation, legacy reconstruction and QC totals. Results are in [results.json](results.json), [predictions.csv](predictions.csv), [vehicles.csv](vehicles.csv) and [spread_audit.csv](spread_audit.csv).

## Decision

Retain v11 as the recorded baseline. Stop extending the same median/IQR/q90 input to more fragments. For a next study, prioritize acquiring vehicle-level service outcomes with dated events, aligned telemetry, and comparable normal vehicles. Those data would allow testing whether the occasional spread excursions precede faults more often than they occur in normal operation. Reserve a separate group of previously unseen physical vehicles for final evaluation once a procedure meets the development gates.
