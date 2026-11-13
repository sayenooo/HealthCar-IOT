# G5 Motor-B — source-bound PRONOSTIA 300-second vibration new input

**Task:** \`future_vibration_indicator\`. **Physical evidence:** PRONOSTIA accelerated **laboratory bearing** tests, separate from Paderborn Motor-A and from any vehicle. This is a future *vibration RMS indicator*, **not** remaining useful life, fault occurrence, a known physical failure time or a probability of an EV failure.

## Exact source/model boundary

- Original immutable Motor ZIP SHA-256: \`d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472\`.
- Original published \`results/full_ingestion/pronostia_features.csv\` is independently bound by the original \`EVIDENCE_SHA256.json\`; **7,532 completed records across six test bearings**.
- The source data is *already published completed-record vibration features*. This adapter does **not** extract horizontal and vertical features from raw 25,600 Hz waveform samples.
- The source input CSV must contain **exactly** the following fields, in order:
  \`bearing_id,record_index,condition_id,source_file,source_blob_sha,elapsed_s,horizontal_centered_rms,vertical_centered_rms,horizontal_kurtosis,vertical_kurtosis,horizontal_crest_factor,vertical_crest_factor,rpm,force_n\`.
- The CSV may include **only an authentic, chronological prefix** of one original held-out bearing's archived published rows. All source metadata, member IDs, source blob identities, \`elapsed_s\` and eight model input features are cross-checked against original records to absolute \`1e-9\` / relative \`1e-12\`. An altered CSV still fails even when its SHA-256 and manifest were both rewritten.
- No \`target_log_rms\`, future RMS, run endpoint, future-normalized age, source labels, held-out test future measurement or other post-observation target may appear as an input field.
- Each of the original six held-out bearings is bound to **exactly one** original \`B_fold{1..6}.joblib\` and its member SHA-256. Original ZIP digest and model member evidence must match before any \`joblib\` (pickle-backed) object is deserialized. No model fitting, new calibration or retuning.
- The model computes rolling **six valid records** within one source bearing, at approximately ten-second intervals. The first five windows and any later state reset are explicitly \`unavailable\` / \`insufficient_valid_history\`, not a synthetic zero risk. A source clock gap resets the history. The frozen runtime alone generates lags, past-only slopes, and history variability; none of these are accepted as untrusted caller inputs.
- Any numeric prediction is a 300-second future horizontal-centered RMS indicator in **source acceleration RMS units**, with the original source-calibrated empirical log interval. It is **not** a guarantee of uncertainty coverage.
- Original results in \`motor_events.jsonl\` are **never** used to compute input features or drive inference; they serve only as an external comparison after inference.

## Offline commands

\`\`\`bash
python scripts/prepare_pronostia_verified_input.py \
  --original-motor-zip "/private/HealthCar_Motor_Research_Experiments_Package(2).zip" \
  --bearing Bearing1_1 --limit 20 \
  --output-dir /private/new_pronostia_input

python scripts/run_pronostia_new_input.py \
  --manifest /private/new_pronostia_input/manifest.json \
  --input /private/new_pronostia_input/completed_features.csv \
  --original-motor-zip "/private/HealthCar_Motor_Research_Experiments_Package(2).zip" \
  --output-dir /private/new_pronostia_scored
\`\`\`

Omitting \`--limit\` exports the full original bearing's chronological sequence. **Never overwrite or publish** the private source/model ZIP or per-record exported CSV and inference JSONL. Both output directories must be new and the model is loaded only after all input/source prechecks.

\`tests/test_g5_pronostia_new_input.py\` contains synthetic source / model cases for exact source fields, no future-target leakage, source prefix, missing history, gap reset, isolated state, frozen model binding, and fail-closed source tampering. The test suite alone is not original archive evidence. Real original-source CLI inference and separate reference comparison must be reported as separate facts, with the exact code commit and environment.

**Open validation:** individual original frozen Motor-B source replays cannot prove independent EV traction motor behavior, reliability in a new physical bearing cohort, physical failure probability, time to real component failure, or prospective generalization. Motor-A Paderborn is a separate data/model domain. Inverter/Thermal/Charging source adapters, canonical Python 3.12, independent EV fault/control labels and all-five G5/G6 scientific gates remain open.
