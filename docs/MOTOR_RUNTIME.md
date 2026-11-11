# Motor feature-to-result runtime

`PaderbornConditionRuntime` and `PronostiaForecastRuntime` connect the existing frozen Motor models to `healthcar.component_result.v1`. Each call executes inference from **published completed-record features**. Raw-waveform extraction, live telemetry and EV traction-motor validation are separate work.

## Reproduce

Use the original Motor research package and the environment in `requirements-integration.txt`:

```bash
python scripts/verify_motor_saved_replay.py \
  --package-root /path/to/HealthCar_Motor \
  --output /path/to/new-motor-replay.json \
  --runtime-output /path/to/new-motor-runtime-results.jsonl
```

Both outputs must be new files outside the source package. Before loading model objects, the verifier checks both feature tables, all nine used artifacts and the reference events against the repository-pinned evidence hashes. It does not fit, retune or write into the package. Saved events are used only for comparison. The JSONL contains newly computed results, including explicit unavailable responses absent from the historical event stream.

The [common runner](COMPONENT_RUNNER.md) includes this as `motor_runtime`, in addition to the existing Motor scientific verifier. See the common runner documentation for the current full verification sequence.

## API and input contract

Add `src` and `components/motor/scripts` to the Python import path:

```python
from motor_runtime import PaderbornConditionRuntime, PronostiaForecastRuntime

# Artifacts must come from the verified original package and the matching fold.
monitor = PaderbornConditionRuntime(bearing_id='K001', artifact=frozen_fusion_artifact)
forecast = PronostiaForecastRuntime(bearing_id='Bearing1_1', artifact=frozen_forecast_artifact)
condition_result = monitor.step(paderborn_completed_record)
forecast_result = forecast.step(pronostia_completed_record)
```

Use one instance per bearing and task. Constructors require the original held-out fold roles, expected feature schema and finite calibration. They validate the model interface; the verifier establishes artifact provenance. Keep supplied fitted estimators immutable while a runtime is active.

| Branch | Required identity and clock | Required measurements/features |
|---|---|---|
| Paderborn condition monitoring | `asset_id=PADERBORN_<bearing_id>`, `bearing_id`, one original `condition_id`, `source_member=<bearing>/<condition>_<bearing>_<record>.mat`, `source_datetime` in `%d.%m.%Y %H:%M:%S` | The 21 `A_FEATURES`: six statistics each for `phase_current_1`, `phase_current_2`, `vibration_1`, plus nominal RPM, torque in Nm and force in N |
| PRONOSTIA future vibration | `asset_id=PRONOSTIA_<bearing_id>`, `bearing_id`, `source_file=acc_00001.csv` format, finite nonnegative `elapsed_s` | Horizontal/vertical centered RMS, kurtosis and crest factor (`BASE_B`), plus `rpm` and `force_n` |

Paderborn statistics are centered RMS, kurtosis, crest factor and the 0–1000, 1000–5000 and 5000–20000 band fractions. Features represent the original completed four-second records, in retained source scales; physical current/vibration units were not established in the original source fields. PRONOSTIA uses the published vibration feature scale. Do not relabel these as road-car sensor units.

All required scalar values must be finite real numbers; booleans, strings, arrays and missing values are rejected. PRONOSTIA RMS must be positive. Additional fields, including fault labels, future targets, supplied lags and supplied predictions, are ignored. The runtime cannot establish waveform provenance or aggregation correctness from feature values alone.

## State and failures

| Situation | Behavior |
|---|---|
| Wrong/missing bearing, asset or source identifier | `source_mismatch`; no state change and no measurement assigned |
| Invalid source time | `invalid_time`; relevant history cleared, prior clock/cooldown retained |
| Reversed time or repeated Paderborn source record | `non_increasing_time`; relevant history cleared, high-water clock/cooldown retained |
| Missing/nonfinite/malformed feature | `missing_or_invalid_input`; valid source time consumed, history cleared |
| Nonpositive PRONOSTIA RMS | `invalid_data`; valid source time consumed, history cleared |
| Model exception, nonfinite prediction or interval overflow | `MotorInferenceError`; no stream-state update and no successful result |

Paderborn alert state is separate for each condition of the selected bearing. The original rule requires a current damage classification and at least two flagged records among the latest three, with a 60-second cooldown. A gap over 30 seconds resets the episode. Distinct records may legitimately have the same second-resolution clock: they are scored, with the episode reset as in the original implementation. Replaying the same source record is rejected. Invalid inputs never erase notification cooldown.

PRONOSTIA owns a maximum six-record history. Six valid observations spaced 10 seconds apart (original tolerance retained) are required; after a gap or rejected input, rebuild that history. Earlier valid records return `insufficient_valid_history`. Predictions target horizontal RMS 300 seconds ahead, with the original log-scale calibration transformed back to source RMS. Future target measurements never enter the history. This branch has no maintenance-alert policy.

## Evidence and limits

See [7 November runtime evidence](../reports/motor_runtime_20261107/README.md). All 8,449 historical available results match, including 80 notifications; 35 additional responses explicitly expose warmup/recovery. No model parameters, calibration, source labels or research acceptance decisions changed.

These are laboratory drive-bearing condition and vibration-indicator results on 12 Paderborn and six PRONOSTIA bearings. Keep the original negative forecast comparison. No Motor RUL, calibrated physical-failure probability, road-EV acceptance or final vehicle integration is claimed. Next engineering work is the Inverter inference boundary.
