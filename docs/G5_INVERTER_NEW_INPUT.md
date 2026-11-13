# G5 Inverter — first source-bound new-input adapter for laboratory IGBT

**Scope:** One pinned original NASA accelerated thermally overstressed IGBT source **session** per invocation. The research model returns **two distinct tasks** per accepted capture: `conditional_vce_monitoring` and nominal **+60-second** `future_vce_indicator`. This is **not** production EV inverter monitoring, independent vehicle fault prediction, remaining useful life, or a calibrated failure probability.

Original package SHA-256: `5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343`. The original source research package contains **622 accepted completed captures**, **four original IGBT devices** and **seven separate sessions**. Each device has one frozen held-out model fold (1–4). Sessions and original start clocks are frozen in `components/inverter/reference/runtime_sources.json`.

## Input generation and frozen inference

```bash
python scripts/prepare_inverter_verified_input.py \
  --original-inverter-zip "/private/HealthCar_Inverter_Completed_Research_Package(2).zip" \
  --device Device2 --session "Device2  1" --limit 20 \
  --output-dir /private/igbt_device2_input

python scripts/run_inverter_new_input.py \
  --manifest /private/igbt_device2_input/manifest.json \
  --input /private/igbt_device2_input/completed_captures.csv \
  --original-inverter-zip "/private/HealthCar_Inverter_Completed_Research_Package(2).zip" \
  --output-dir /private/igbt_device2_scored
```

The CSV contains exactly the identity and clock columns `device_id,session_id,source_member,capture_index,epoch,setting_epoch,switching_capture`, followed by the eight pinned monitoring features (`FEATURES_A` in runtime sources) and `vce_on_median`. It does **not** accept future measured collector-emitter voltage, nominal +60s target, next-capture values, future residuals, caller-provided lags, labels or original reference predictions. No model fitting occurs.

The new-input parser checks the **whole immutable ZIP SHA**, original published `results/modeling_cohort.csv` member SHA, source session/feature schema, and exact chronological **prefix** of that session. Each submitted completed-capture feature value must match the pinned original table to the specified tolerance; modifying a CSV and recomputing its manifest hash does not make it trusted. The original fold's model entry `results/models/inverter_fold{1..4}.joblib` must match its research source SHA before deserializing its pickle-backed frozen estimator. The stream runner preserves the original clock and context-age validation, three valid capture warmup for forecasting, 120-second research-notification cooldown, and per-session state isolation. Both task results from one capture are returned together or neither is accepted when the estimator faults.

Outputs: new source-scoped `inverter_new_input_results.jsonl` with two normalized records/capture, plus `summary.json` with input, model, output hashes and separate availability/notification counts. Both output folders must be fresh and **must remain private**.

## Explicit scientific limits

The source is published **preprocessed capture features** with retrospective waveform QC. Neither command reconstructs high-frequency raw `.mat` captures, and the source's voltage scale and physics cannot be treated as a validated road EV inverter sensor. A monitoring review notification is **not a physical failure event**. The nominal +60-second voltage indicator is a source-defined regression target, not time-to-failure, and forecast uncertainty is source-calibrated with unverified deployment coverage.

`tests/test_g5_inverter_new_input.py` exercises both tasks, initial forecast warmup, strict source/fold, target exclusion, and invalid source/member/model SHA handling with synthetic fixtures. This is not a replacement for a real original ZIP execution and independent archived reference comparison. Even after a full original-source replay, `g5_full_acceptance=false` and `g6_independent_ev_acceptance=false` until separate five-component integration and independent field fault/control validation.


## Verified original source — seven-session checkpoint (13 Nov 2026)

[Original IGBT new-input full session audit](../reports/g5_inverter_new_input_20261113/README.md) now records **actual new source/model CLI execution on the exact original ZIP**, not only synthetic CI. All **7/7 original sessions**, **622** historical completed captures and **1,244 / 1,244** normalized two-task results were checked against immutable archived events with zero discrepancies. **1,196 available, 48 explicit unavailable, 16 bounded research notices**. This is **historical source-feature reproducibility**, not raw waveform extraction or independent EV fault validation.
