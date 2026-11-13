# G5 Motor-A new-input — original Paderborn 12/12 archive execution (13 Nov 2026)

## Verified original-source engineering checkpoint

On the actual original private **\`HealthCar_Motor_Research_Experiments_Package(2).zip\`**, verified by its immutable project registry SHA-256 \`d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472\`, both **new Draft PR #14 Paderborn entry-point scripts** were executed:

- \`scripts/prepare_motor_verified_input.py\`: publishes only declared, label-free completed Paderborn feature rows from the verified original research feature table (one historical bearing per run, all rows).
- \`scripts/run_motor_new_input.py\`: verifies the original source/feature table digest, every supplied numeric completed feature and source identity, selected held-out fold and model SHA, then runs the **actual original frozen \`PaderbornConditionRuntime\`**. No model retraining or threshold tuning.

The branch's **exact source-only code** was recovered from the short-lived GitHub Actions source artifact corresponding to commit \`47b87be9\`; the private original research archive and its data/models were never uploaded to GitHub. Local scientific packages: Python **3.13.5**, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, SciPy 1.17.0, joblib 1.5.3. Canonical 3.11/3.12 original archive execution is a separate future check; a green CI suite alone does not claim it.

An independent offline comparison read the original archive's \`results/models/motor_events.jsonl\`, applied the project's exact \`adapt_result\` to archived historical events and compared **every full normalized field** of the new result stream by source member, source timestamp and asset ID. All 952 records matched, using absolute tolerance \`1e-9\` for numeric fields; zero unmatched original events. It also verified 80 source-limited research notifications and 371 review flags.

| Paderborn laboratory bearing | New result records | Review flags | Research notifications | Archived full-result comparison |
|---|---:|---:|---:|---|
| K001 | 80 | 49 | 9 | PASS |
| K002 | 78 | 59 | 9 | PASS |
| K003 | 80 | 0 | 0 | PASS |
| K004 | 80 | 0 | 0 | PASS |
| K005 | 80 | 20 | 3 | PASS |
| K006 | 80 | 0 | 0 | PASS |
| KA04 | 79 | 79 | 11 | PASS |
| KA15 | 77 | 76 | 26 | PASS |
| KA16 | 79 | 0 | 0 | PASS |
| KI04 | 80 | 0 | 0 | PASS |
| KI14 | 80 | 9 | 1 | PASS |
| KI16 | 79 | 79 | 21 | PASS |
| **TOTAL** | **952** | **371** | **80** | **952/952 PASS** |

**Execution interruption boundary:** the first local multi-bearing loop stopped under a tool wall-time limit after the first seven fully completed source/model pairs. A second invocation resumed from the already completed, immutable per-bearing result folders, executed the remaining five pairs and then independently rechecked all twelve source/model outputs against the original reference. No interrupted parent process is described as an uninterrupted one-process PASS.

The frozen models are selected using their project-defined **held-out bearing folds** (3 Paderborn models across the 12 named bearings), with no mixing of the PRONOSTIA vibration forecast task. All source ids, input table versions and model SHA digests are pinned; each completed feature row is compared against the archived source table. The original low-level Paderborn MAT waveform preprocessing was **not rerun**. A source-feature-replay PASS is not a raw-waveform lineage proof.

## What remains open

1. **Motor-B:** the independent PRONOSTIA laboratory \`future_vibration_indicator\` 300-second feature path and frozen model interface have not yet received a new-input adapter; this Paderborn 12/12 result does not cover them.
2. **G5 five-component scenario:** new source-bound Motor-B, Inverter, Thermal and Charging paths, and latest-branch all-five-original-package 12-step full runner verification remain open. Battery has separate recorded evidence.
3. **G6 reproducibility:** a canonical 3.11/3.12 original-package execution, two independent full G5 replays, controlled time/RAM profiling and a resumable multi-component orchestration remain unclosed.
4. **Scientific evidence:** these records were generated from **laboratory drive-bearing** data. The binary model label \`healthy_state\`/\`damaged_state\` is a source-defined classification, *not* an independent EV traction-motor diagnostic outcome, probability of physical failure, or deployable prognosis. No new physical bearing cohorts or EV VINs are claimed. \`fully_integrated=false\`, \`g5_full_acceptance=false\`, \`g6_independent_ev_acceptance=false\`.

Only aggregate counts and methods are recorded here. **Do not publish** the original Motor research ZIP, raw Paderborn feature table, private model files, generated per-record JSONL or individual laboratory source recordings.
