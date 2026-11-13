# HealthCar G5 — first Motor new-input adapter: Paderborn laboratory bearing A

**Status:** source-scoped Paderborn **completed-feature input** MVP; not live raw waveform extraction, not traction-motor EV diagnosis, not independent fault-prognosis validation, not full five-component integration.

The original pinned Motor research archive SHA-256 is \`d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472\`. The code rechecks this entire trusted archive before opening **any** frozen joblib object. It independently verifies the embedded \`EVIDENCE_SHA256.json\` digest of the historical \`results/full_ingestion/paderborn_features.csv\` and the exact \`A_fold{fold}_fusion.joblib\` asset.

## Producer and actual frozen model inference

\`\`\`bash
python scripts/prepare_motor_verified_input.py \
  --original-motor-zip /private/HealthCar_Motor_Research_Experiments_Package2.zip \
  --bearing K001 --limit 20 \
  --output-dir /private/new_k001_input

python scripts/run_motor_new_input.py \
  --manifest /private/new_k001_input/manifest.json \
  --input /private/new_k001_input/completed_features.csv \
  --original-motor-zip /private/HealthCar_Motor_Research_Experiments_Package2.zip \
  --output-dir /private/new_k001_scored
\`\`\`

This example chooses the first 20 **source-time-sorted** records for the historical \`K001\` held-out bearing, not 20 new sensor measurements or a new independent physical bearing. The producer does **not** include the archived \`label\`, hidden maintenance outcome, reference predictions or any test target in its versioned model-input CSV. The runtime calls the existing \`PaderbornConditionRuntime\` with the correct pinned three-fold trained model and source-local notification state. Outputs are actual new normalized \`healthcar.component_result.v1\` records.

**Trust boundaries:** feature values are matched *one by one* within \`1e-9\` absolute / \`1e-12\` relative tolerance against the published archived feature table. Exact source member IDs, condition, test bearing, source datetime, channel/context schema and chronological order are required. A modified CSV with a freshly recalculated manifest hash is still rejected. Model provenance is bound to the exact archive and exact joblib member hash. The result summary records \`raw_waveform_provenance_recomputed=false\` because no original 4-second Paderborn raw MAT waveform was newly transformed into features. This is an approved **source-feature-level** attestation, not raw signal lineage or an external test.

Only Paderborn \`bearing_condition_monitoring\` is supported by this first Motor input route. The **other Motor research branch** is PRONOSTIA \`future_vibration_indicator\` (300-second laboratory vibration forecast) with separate time, history and input feature meanings. A PRONOSTIA adapter and waveform-to-feature verification are not implemented here. Mixing their asset IDs, source clocks, targets or model binaries must remain forbidden.

## Engineering tests and scientific limits

\`tests/test_g5_motor_new_input.py\` tests supported synthetic completed-feature input passing into the **real** Paderborn runtime, preservation of source identity, alert state, prohibited labels, wrong fold/source/clock, modified input features despite updated SHA, duplication and invalid model fail-closed behavior. These tests are explicitly synthetic; CI alone does **not** establish success using the private original Motor ZIP.

A successful output means **laboratory bearing classification**, never a road EV traction-motor condition or independently validated future fault probability. The original analysis found source-specific fusion classifier metrics that must not be rewritten as EV diagnostic performance. All G5/G6 acceptance flags remain false until their separate original-source and independent validation criteria are met.

Original five-package 12/12 G5 and true independent physical EV Battery/Motor validation remain **open**. Keep PR #14 Draft.


## Real original-package checkpoint (13 November 2026)

[The real Paderborn Motor-A original ZIP report](../reports/g5_motor_paderborn_new_input_20261113/README.md) documents execution of **both actual branch CLIs** on all **12 frozen held-out laboratory bearings**. For all original records, the newly computed normalized result was compared against the original archived Motor event by exact source member, asset and clock: **952/952 records matched**, including **371 review flags and 80 research notifications**, with zero unmatched historical events. The multi-bearing private run was resumed after an external execution timeout rather than claimed as one uninterrupted process. This is the historical source-feature-level Motor-A engineering checkpoint, not new independent fault evidence, raw MAT waveform preprocessing or Motor-B.
