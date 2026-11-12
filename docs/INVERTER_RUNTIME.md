# Inverter capture-feature runtime

`IGBTSessionRuntime` executes the existing frozen models and returns two `healthcar.component_result.v1` results for each accepted capture: current conditional Vce monitoring (`A`) and a nominal 60-second Vce forecast (`B`). It consumes pre-audited capture features from four laboratory IGBTs. It does not extract waveforms or establish EV inverter acceptance.

## Reproduce

Use Python 3.11/3.12 and `requirements-integration.txt`, with the original Inverter research package:

```bash
python scripts/verify_inverter_saved_replay.py \
  --package-root /path/to/HealthCar_Inverter \
  --output /path/to/new-inverter-replay.json \
  --runtime-output /path/to/new-inverter-runtime-results.jsonl
```

Both outputs must be new files outside the input package. Before loading any model, the verifier checks the cohort, task cards, execution protocol, reference events and four artifacts against [runtime_sources.json](../components/inverter/reference/runtime_sources.json). These identities were extracted from the original ZIP after checking its SHA-256 against `components/research_packages.json`.

The verifier executes both tasks on all 622 retained captures. Saved events are comparison targets only. It does not train, retune or write into the source package. The [common runner](COMPONENT_RUNNER.md) includes this as `inverter_runtime`; see that document for the current complete workflow.

## API

With `src` and `components/inverter/scripts` on the Python import path:

```python
from inverter_runtime import IGBTSessionRuntime

# Load only the verified original artifact for this device's held-out fold.
runtime = IGBTSessionRuntime(
    device_id='Device2', session_id='Device2  1', artifact=frozen_artifact)
results = runtime.step(completed_capture_features)
monitoring = results['A']
forecast = results['B']
```

Each instance binds one exact source device, session and source member. Its elapsed clock starts at that session's first retained cohort capture, as in the archived replay. Starts, seven original session identities and four fold assignments are fixed in the source manifest; callers cannot change the start to reinterpret a clock. Constructor checks cover fold roles, protocol identity, selected-model interfaces, feature order, episode policy and nonnegative finite residual calibration. Model provenance is checked by the replay verifier. Keep supplied fitted estimators immutable during use.

## Required inputs

| Fields | Contract |
|---|---|
| `asset_id`, `device_id`, `session_id`, `source_member` | Exact pinned source identity; asset format is `NASA_IGBT_Device2` for Device2 |
| `capture_index` | Finite nonnegative integer; booleans and previously consumed indices are rejected |
| `epoch` | Finite original source clock, at or after the pinned start and strictly increasing within the session; no timezone/Unix-clock conversion |
| `setting_epoch` | Finite original controller-setting clock; setting age must be 0–60 seconds |
| `setting_supplyVoltage`, `setting_gateVoltage`, `setting_switchingFrequency`, `setting_dutyCycle`, `setting_highTemp` | Original controller context values in the published source scale |
| `gate_q05`, `gate_q95`, `on_fraction` | Published capture summary features from the original waveform audit |
| `vce_on_median` | Measured on-region collector-emitter voltage indicator, in source-recorded volts |
| `switching_capture` | A true boolean identifying the supported audited waveform region |

All numerical channels must be finite real scalars; strings, booleans, arrays and missing values abstain. NumPy numeric scalars are supported. No new sensor-bound clipping or physical calibration is introduced. Additional fields are ignored, including caller-supplied lags, slope, `vce_now`, future targets and predictions. Caller input is not mutated.

These features carry the original retrospective cohort QC. The runtime does not prove waveform quality or physical calibration from summary values alone; it must not be presented as a generic live sensor adapter.

## History, alerts and failures

The existing `InverterAdapter`, prediction functions and event semantics are reused. Forecasting requires three valid observations in one session, with each gap greater than zero and at most 60 seconds. Gaps and rejected measurements clear forecasting history. Controller-setting changes reset the alert episode, while forecast history retains the original behavior of spanning such changes. Future targets never enter that history.

The fold's original episode policy remains fixed. Repeated evidence must span at least 20 seconds for the repeat policies; notification cooldown is 120 seconds; two normal captures close an episode. The forecast branch never emits maintenance notifications. Interleaved runtime instances do not share histories, episodes or cooldown.

| Situation | Result and state effect |
|---|---|
| Wrong/missing source identity | Both tasks unavailable with `source_mismatch`; no state change |
| Missing/nonfinite/invalid source time | `invalid_time`; clear history/active episode, retain clock high-water and cooldown |
| Duplicate or reversed clock | `non_increasing_time`; clear history/active episode, retain high-water and cooldown |
| Repeated capture at a later clock | `invalid_data`; clear history/active episode without advancing the clock |
| Invalid capture index or missing/malformed numerical channel | `missing_or_invalid_input`; consume a valid new clock and clear history/active episode |
| Stale or future settings | `stale_or_future_context`; consume clock, clear history/active episode |
| Unsupported waveform region | `no_supported_waveform_region`; consume clock, clear history/active episode |
| Fewer than three valid captures | Monitoring available; forecast `insufficient_valid_history`, with no estimate or interval |
| Model exception, malformed/nonfinite output or interval overflow | `InverterInferenceError`; restore both branches' pre-call state and emit neither result |

Unavailable results do not report a healthy state, zero risk or a maintenance notice. Invalid inputs preserve the previous notification time, so a data problem cannot bypass cooldown. For unexpected model failures, the same capture may be retried after correcting the execution problem.

The model module's output-directory creation now happens inside its training `main()` rather than at import time. Importing inference code is read-only and works without generated result folders. Original import hashes and this subsequent change are recorded separately in `IMPORT_PROVENANCE.json`.

## Evidence and remaining work

See [11 November runtime evidence](../reports/inverter_runtime_20261111/README.md): all 1,244 results match the archived reference, including 48 unavailable forecasts and 16 notifications. Numerical tolerance is absolute `1e-9`; metadata, recommendations and flags must match exactly.

A remains conditional source-reference monitoring; B remains a voltage-indicator forecast, with original evaluation targets matched at 60 ±12 seconds. Neither is a fault diagnosis, RUL estimate or physical-failure probability. The original weak monitoring improvement and persistence-selected forecast results remain unchanged. EV inverter acceptance and whole-vehicle integration stay open. The [Thermal inference boundary](THERMAL_RUNTIME.md) is now implemented; the [Charging inference boundary](CHARGING_RUNTIME.md) is also implemented.
