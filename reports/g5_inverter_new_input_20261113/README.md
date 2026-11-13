# G5 Inverter new-input — seven genuine original IGBT source sessions, 13 Nov 2026

**Real source-feature engineering checkpoint: PASS.** The original private `HealthCar_Inverter_Completed_Research_Package(2).zip` matched the frozen registry SHA-256 `5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343`. The exact new source-bound `scripts/prepare_inverter_verified_input.py` and `scripts/run_inverter_new_input.py` were executed against the **real original research ZIP** for **all seven** held-out original IGBT laboratory device sessions. These commands were obtained from GitHub's short-lived **source-only** artifact for branch checkpoint `fea27273`, including the fix for source clock precision; no research ZIP, model binary, raw waveform or per-record result stream was uploaded to GitHub.

The original published completed-capture cohort was SHA-verified against `components/inverter/reference/runtime_sources.json`, each output CSV was a verified chronological session prefix, each frozen fold model was verified against the original source evidence SHA before joblib loading, and output JSONL SHA-256 matched the actual summary. Each newly computed normalized monitoring/forecast result was then **independently compared by full nested fields and numerical values** to the original archive's `results/models/inverter_events.jsonl`, using absolute numeric tolerance 1e-9 and exact metadata/decision matching.

| Original source device/session | Captures | Two-task normalized outputs | Original full-field comparison |
|---|---:|---:|---|
| Device2 / Device2  1 | 98 | 196 | PASS |
| Device2 / Device2b  1 | 61 | 122 | PASS |
| Device3 / Device3  1 | 82 | 164 | PASS |
| Device3 / Device3b  1 | 51 | 102 | PASS |
| Device4 / Device4  1 | 99 | 198 | PASS |
| Device4 / Device4b  1 | 136 | 272 | PASS |
| Device5 / Device5  1 | 95 | 190 | PASS |
| **TOTAL** | **622** | **1,244 / 1,244** | **PASS, no mismatches** |

**Output status:** 1,196 available results; 48 explicit unavailable results, mainly causal three-capture 60s-forecast warmup; 16 bounded research notifications. Every result matched its original archived reference, including source/clock, interval, decision and notification metadata. **No difference between live newly executed frozen model output and the saved research result was detected.**

The private local environment was Python 3.13.5 (not a fresh canonical Python 3.12 original-source run). The source-only code Git SHA and pinned original ZIP identities are recorded separately; original private CSVs, per-capture records, model objects and logs remain private. CI unit tests are synthetic and not substituted for this original-source experiment.

## Evidence limitations / next engineering checkpoints

- This validates **published preprocessed completed-capture features**; raw IGBT `.mat` waveform-to-feature transformation was NOT rerun in this checkpoint, nor was original low-level oscilloscope calibration reverified.
- Original IGBTs are four NASA **laboratory** devices, NOT four EV traction inverters. Conditional Vce monitoring and a +60s Vce-indicator forecast do not measure physical future EV inverter fault probabilities, battery faults or remaining life.
- Frozen model source/reference agreement proves **reproducibility**, not independent model generalization. The original monitoring improvement (about 1.9%) remains below the separately declared 5% usefulness target; replay agreement cannot change that scientific metric.
- Five-component latest-code G5 12/12, independent five-package G6 two-run reproducibility, original raw-waveform lineages and genuinely independent EV field failure/control labels remain **OPEN**. Only the bounded historical IGBT source-feature new-input path is engineering-verifiable here. No `fully_integrated`, `g5_full_acceptance` or `g6_independent_ev_acceptance` flags have been raised.

Entry point and data contract: [G5 Inverter New Input](../../docs/G5_INVERTER_NEW_INPUT.md). All original-source model inference and numerical reference reconciliation was performed **locally**, with aggregate counts only reported here.
