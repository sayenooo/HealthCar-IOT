# Battery measurement-to-result runtime

`BMWVoltageRuntime` connects the existing frozen BMW voltage model to `healthcar.component_result.v1`. Each `step` consumes actual completed-window measurements, executes the model when history is sufficient and returns the common result with the original recommendation and alert policy.

This covers Battery **A: retrospective BMW pack-voltage monitoring**. It does not implement live OBD sampling, NC2023 anomaly detection, SOH prediction, remaining life, or independent Battery EV validation. Eight trips are not asserted to be eight independent vehicles.

## Reproduce the complete chain

From the repository root, using the pinned original Battery package:

```bash
python scripts/verify_battery_saved_replay.py \
  --package-root /path/to/HealthCar_Battery \
  --output /path/to/battery_replay.json \
  --runtime-output /path/to/new_battery_runtime_results.jsonl
```

The verifier checks source hashes, builds the completed 10-second windows from the raw CSV files, loads the frozen model for each corresponding trip, executes the new runtime and compares every result to the preserved reference. The JSONL contains **newly computed inference results**, not copied saved predictions. An existing `--runtime-output` file is rejected. The optional flag may be omitted when only the verification summary is needed.

The [common component runner](COMPONENT_RUNNER.md) invokes this automatically and writes `battery_runtime_results.jsonl` next to `battery_replay.json`. Its overall eight steps still keep source domains separate.

## Python interface

With `components/battery/scripts` on the Python import path:

```python
from battery_runtime import BMWVoltageRuntime

# artifact is the corresponding trip's trusted frozen joblib object:
# {'bundle': ..., 'thresholds': ...}; loading/verification is shown in the replay script.
runtime = BMWVoltageRuntime(trip_id='TripA01', **artifact)
result = runtime.step(completed_window)
```

Use one runtime instance for one trip and its matching frozen artifact. Instances can be called in interleaved order; they do not share measurement history, alert streaks or cooldown state. Construct a fresh instance for another trip. The low-level constructor checks the model interface and calibration values, while the replay/package verification establishes the correspondence and provenance of the actual model file. Do not reuse this source-bound adapter for an unvalidated new vehicle or fit another model through an already running instance.

## Input schema

`completed_window` is a mapping containing:

| Field | Meaning / unit |
|---|---|
| `asset_id` | Exactly `BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID`, the source-scoped identity; no confirmed VIN |
| `trip_id` | Same original BMW trip selected at construction |
| `window_end_s` | Elapsed trip seconds at the end of a completed 10-second window, starting at 10; strictly increasing |
| `current_a` | Mean signed battery current, A |
| `soc_pct` | Mean SOC, percent |
| `battery_temp_c` | Mean battery temperature, °C |
| `ambient_temp_c` | Mean ambient temperature, °C |
| `speed_kmh` | Mean vehicle speed, km/h |
| `accel_mps2` | Mean longitudinal acceleration, m/s² |
| `voltage_v` | Mean measured pack voltage, V; the concurrent target observation |

Each window represents exactly 100 source samples at 0.1-second spacing. The runtime consumes these means; it cannot verify the underlying sample count from means alone. The source loader performs that check during the replay. Additional source/preprocessing fields are ignored; future labels or a supplied `previous_voltage_v` are never used by the runtime.

Inputs must be finite numeric scalars; booleans, numeric strings and arrays are rejected. Bounds retained from the original monitor are SOC 0–100, voltage greater than zero and speed at least −0.5 km/h. These are input checks, not OEM health limits. The signal does not forecast future voltage: it compares a current completed-window voltage with its calibrated expectation.

## State and failure behavior

| Situation | Response / effect |
|---|---|
| First valid window | `unavailable`, reason `warmup`; current measurement retained, prediction null |
| Subsequent valid window | Existing model prediction, residual-band interval, review/notification and recommendation in the common contract |
| Wrong or missing source identity | `source_mismatch`; no measurement assigned, no clock/history/cooldown change |
| Missing, nonfinite, negative or off-grid time | `invalid_time`; history/streak cleared, last accepted clock and cooldown retained |
| Duplicate/reversed source clock | `non_increasing_time`; history/streak cleared, high-water clock and cooldown retained |
| Missing or malformed required channel | `missing_or_invalid_input`; valid source time consumed, history/streak cleared |
| Values outside retained input bounds | `invalid_data`; valid source time consumed, history/streak cleared |
| Gap between completed windows | Original monitor resets history; next valid window is warmup |
| Unexpected model exception or invalid output | `BatteryInferenceError`; stream state rolled back; no successful result emitted |

Normal alert behavior is unchanged: two consecutive flagged windows and a 60-second notification cooldown. Input failures do not reset cooldown to manufacture a new alert. Every unavailable response has null prediction/probability and no maintenance notification; a software inference error is never reported as healthy.

## Verification and remaining scope

See [runtime evidence](../reports/battery_runtime_20261107/README.md): all 555 windows across eight trips match the archived contract after normalization, with exact identity/text/flags and absolute numeric tolerance `1e-9`; the same six notifications are emitted. Regression tests cover interleaving, invalid inputs, gaps, source mismatch, cooldown preservation and failed-model rollback.

The shared source loader now supports `write_outputs=False`; the verifier uses it so checking the package does not regenerate its input tables or unrelated repository reports. The original experiment keeps its default output-writing behavior.

Next, connect the next component's existing inference entry point with the same explicit input/state contract. Laboratory SOH and current NC2023 Battery validation remain separate research paths; this runtime does not close their acceptance gates.
