# Charging inference interfaces

`components/charging/scripts/charging_runtime.py` connects two separate frozen research tasks to `healthcar.component_result.v1`. Each runtime owns its source history; controlled recordings and reported charging posts never become one physical EV. No model is trained or retuned by either interface. Importing the research helpers creates no output directories.

Use the integration environment (`requirements-integration.txt`) and put `src` and `components/charging/scripts` on `PYTHONPATH`. Load model objects only from the trusted original package after checking the hashes in `components/charging/reference/runtime_sources.json`. The standalone verifier performs those checks before loading any model. Constructors validate model metadata but cannot authenticate an arbitrary caller-supplied Python model object.

## Controlled current response

```python
runtime = ChargingCurrentRuntime(trial_id, frozen_fold_bundle)
result = runtime.step(snapshot)
monitoring = result['monitoring']
expectation = result['expectation']
```

The trial must be one of the 238 retained source recordings and its bundle must match the frozen fold, protocol and feature order. The source identity is `OSF94gkc:<recording-sha256>`.

| Input | Contract |
|---|---|
| `trial_id`, `source_id` | Exact pinned recording identity |
| `time_s` | Finite source elapsed seconds, 0.1 s grid, within the pinned snapshot range, strictly increasing |
| `current`, `voltage` | Finite real measurements; signed current in A is preserved |
| `current_age_s`, `voltage_age_s` | Measurement ages from 0 through 0.05 s |
| `current_source_s`, `voltage_source_s` | Actual observation clocks consistent with snapshot minus age and the recording start |

Six consecutive valid snapshots build the features. Supplied lag, slope, target or future-label fields are ignored. Monitoring compares the current measurement with the expectation issued at the preceding snapshot; it never recomputes that previous expectation using the new measurement. The new expectation is for `time_s + 0.1 s`. Each step returns both task results and a separate feature `input_quality`.

Three consecutive residual excursions open an episode; two normal assessments close it. Only the opening emits a notification. Time gaps reset feature and episode history. Invalid numeric inputs, stale/future measurements and invalid clocks yield explicit unavailable results. A voltage problem can prevent a new expectation while the already-issued current expectation is still assessable. A source mismatch leaves the bound history untouched. Non-increasing or invalid time clears pending predictions without lowering the clock high-water mark. Model exceptions, invalid output shapes, nonfinite estimates and interval overflow raise `ChargingInferenceError` and restore the entire pre-call state, allowing a corrected retry.

The source snapshots come from the released-file preparation, including its source-specific interpolation. This is a replay interface for that representation, not a newly validated live sensor interpolation policy. The nominal 90% residual interval is empirical and has no guaranteed coverage.

## Technical session termination risk

```python
runtime = ChargingSessionRiskRuntime(post_id, frozen_risk_bundle)
for completion in available_completion_reports:
    runtime.record_completion(completion)
runtime.confirm_history_through(session_start)
result = runtime.step(session_start_record)
# Or process ordered starts with one atomic frozen-model call per batch:
results = runtime.step_many(ordered_start_records)
```

| Input or operation | Contract |
|---|---|
| Post identity | One of the 92 released charging-post identifiers; no physical EV identity is inferred |
| Row identity | Original integer `row_id` and `Figshare28182251v3:row_<row_id>`; IDs are assigned before invalid rows are removed |
| Start record | `start`, `Charging Post ID`, `Location Information`, `District Name`, row/source identity |
| Completion report | Same identity plus `start`, `end`, `reported_at` and exactly one of the six released outcome flags |
| Source clock | Naive source-local ISO timestamp; no timezone is invented |
| Issuance window | At or after frozen calibration end, 1 July 2021; before 1 January 2022 and no later than the source's last end |
| Completeness watermark | Caller assertion that all completion reports strictly earlier than this timestamp have been ingested |

Historical completions may start at the beginning of the pinned source, before the model issuance window. Their end must follow their start, and a report cannot become available before its end. The six flags are `is_full_charge`, `is_user_stop`, `is_nonsystem_fault`, `is_system_issue`, `is_EV_fault`, `is_other_fault`. Only the middle three technical-code flags define the target; `is_other_fault` remains a competing non-target outcome.

At each start, history includes only the same post's sessions with **both `end < start` and `reported_at < start`**. Equality is excluded. Future reports may be buffered but cannot enter earlier features. The 7/30-day windows include their lower endpoint and use the original Beta(1,9) smoothing. The runtime derives calendar/history features itself; supplied numeric features and current-session outcomes are not used.

Without a completeness assertion through the requested start, the result is `insufficient_data`. A complete empty history legitimately produces the frozen prior; it is distinct from an unknown feed. Watermarks cannot move backwards, and a later submission of an earlier-available report cannot contradict a previous completeness assertion. For a genuinely delayed report, supply its actual later `reported_at`. The API trusts that the caller's timestamps, source IDs and completeness assertion are truthful; it is not a telemetry authentication service.

Starts must be nondecreasing, and each row may be issued once. Different sessions at the same timestamp are allowed. Invalid rows do not consume their IDs. A model or calibrator exception, malformed probability matrix, unexpected class order or nonfinite/out-of-range probability aborts the prediction batch without advancing its issued IDs or time. Probability classifiers must expose classes `[0, 1]`. Completion ingestion is separate from prediction and is not rolled back by a failed prediction batch.

The original dataset does not log outcome-report availability. Reference replay explicitly assumes `reported_at = end`; delayed reports are separately tested. This assumption and the completed-session selection bias remain limitations. The resulting probability concerns a **reported technical termination code within 30 minutes**, not physical vehicle/charger failure. `physical_failure_probability` stays null.

## Reproduce and interpret evidence

```bash
PYTHONPATH=src python scripts/verify_charging_saved_replay.py \
  --package-root /path/to/verified/HealthCar_Charging \
  --output /path/to/new/charging_replay.json \
  --runtime-output /path/to/new/charging_runtime_results.jsonl
```

Outputs must be distinct new paths outside the source package. A failed or interrupted stream retains `.partial`. The verifier hashes 19 source/model/reference files before deserialization, checks all available archived results with absolute numeric tolerance `1e-9` and exact metadata/flags, compares feature-quality states separately, and reconstructs every saved session-history row directly from the raw transaction ZIP with tolerance `1e-12`. Risk inference is batched per post, with three additional single-record comparisons per post.

See [12 November evidence](../reports/charging_runtime_20261112/README.md). The A monitoring improvement remains 1.54%, below its 5% gate. B retains the original 11.94% Brier improvement over prevalence on 155,841 test sessions, all from already-seen posts. No unseen-station or physical-EV validation is added. The common launcher now includes this replay as its twelfth configured step; the current checkpoint reports focused Charging verification, not a new full twelve-step run.

Next engineering work is a source-aware orchestration/demo layer that preserves separate assets and unavailable states. Independent Battery EV validation and final vehicle integration remain open.
