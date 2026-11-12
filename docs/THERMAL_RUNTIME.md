# Thermal causal snapshot runtime

`ThermalSessionRuntime` connects the original frozen Thermal models to `healthcar.component_result.v1`. It accepts completed 10-second snapshots for the four source CUPRA Born vehicles. Each instance owns one pinned recording segment and all four horizon bundles. Recording segments are not asserted to be trips.

Monitoring compares the current measured coolant-inlet temperature with a 10-second prediction issued at the previous snapshot. Separately, the current snapshot can issue forecasts at 30, 60 and 120 seconds. Neither current assessment nor future forecasting consumes future observations, future availability or supplied target/lag columns.

## Use with trusted artifacts

Install the [integration requirements](../requirements-integration.txt) and verify the original Thermal archive hash in [research_packages.json](../components/research_packages.json) before loading its joblib files. Deserialization is only for the trusted, pinned package. The full replay verifier checks the source, grid, reference-result and model hashes before loading models.

```python
import sys
from pathlib import Path
import joblib

sys.path[:0] = ['src', 'components/thermal/scripts']
from thermal_runtime import ThermalSessionRuntime

package = Path('/path/to/verified/HealthCar_Thermal')
bundles = {h: joblib.load(package / f'results/models/CUP2_h{h}.joblib')
           for h in (10, 30, 60, 120)}
runtime = ThermalSessionRuntime(asset_id='CUP2', session_id='CUP2_00343', bundles=bundles)

# Feed this segment's completed snapshots in increasing source-time order.
result = runtime.step(snapshot)
monitoring = result['monitoring']
forecast_60s = result['forecasts'][60]
feature_quality = result['input_quality']
```

Use a different instance for each vehicle/segment. Constructor checks bind the horizon, feature order, model version, source commit, calibration and test-vehicle identity. The entry point does not authenticate arbitrary supplied values or deserialize models itself; use the verified source pipeline. It is not a generic live OBD adapter.

## Required snapshot

| Field | Requirement |
|---|---|
| `asset_id`, `session_id` | Exact pinned vehicle and recording-segment identity |
| `time` | Original timezone-unspecified timestamp, on the 10-second grid and within that segment's pinned bounds |
| `temp` | Observed coolant temperature at inverter inlet; −40 to 200 °C |
| `stator` | Stator temperature; −20 to 250 °C |
| `speed` | Original source speed channel; 0 to 254 |
| `ambient` | Ambient temperature; −40 to 215 °C |
| `aux` | Original source auxiliary channel; −20,000 to 20,000 |
| `<channel>_source_time` | Timestamp of the actual observation used for each of the five channels; cannot precede the segment's raw temperature start |
| `<channel>_age_s` | Finite age agreeing with `time - source_time`, within absolute 1 microsecond |

Channel values must be finite numeric scalars; booleans and numeric strings are rejected. Freshness limits are 7.5 s for `temp`, 15 s for `stator`, 3 s for `speed`, 30 s for `ambient`, and 3 s for `aux`; negative ages are invalid. Upstream raw-data QC still handles duplicate/conflicting sensor timestamps and measurement validity. Unknown timezone conversion is not invented.

The runtime derives the 30-second temperature slope from four consecutive valid temperature snapshots. It derives temperature-minus-ambient and stator-minus-temperature itself. Other supplied columns are ignored.

## State and result semantics

Each call returns one monitoring result, three forecast results and a separate feature-quality state. Forecast observations stay null. Monitoring retains the previous issue time, current assessment time and current observation. Empirical intervals, thresholds, selected models, recommendations and 3-excursion/2-normal episode policy are unchanged. Forecast branches do not emit maintenance notifications.

| Situation | Result and state effect |
|---|---|
| Wrong/missing vehicle or segment | `source_mismatch` for all tasks; state unchanged |
| Invalid, timezone-aware, off-grid or out-of-segment clock | `invalid_time`; clear history/pending prediction/episode, retain last accepted clock |
| Repeated or reversed clock | `non_increasing_time`; clear history/pending prediction/episode, retain clock high-water |
| Gap larger than one snapshot | Expire pending monitoring; restart temperature history and episode |
| Missing or malformed temperature | `insufficient_data`; no monitoring assessment; clear temperature history and pending prediction |
| Stale/future/inconsistent temperature provenance | `stale_or_future_input`; clear temperature history and pending prediction |
| Missing or stale auxiliary input | New forecasts unavailable; valid temperature can still assess the previous prediction and enter temperature history |
| Fewer than four consecutive valid temperatures | Forecast `warmup`; no new numerical forecast |
| Model exception, nonfinite output, wrong output shape or interval overflow | `ThermalInferenceError`; restore all stream state and emit no partial result; retry after correcting execution |

After an auxiliary-input interruption, forecasting can recover immediately if the four-temperature history remains valid. After a temperature interruption, it requires four new consecutive valid temperatures. A previous prediction is assessed only at its exact target snapshot; an expired prediction is never reused. Three consecutive assessed residual excursions open an episode, two consecutive normal assessments close it, and unavailable/gapped assessments reset it. There is no added cooldown.

Unavailable results have null predictions and probabilities, with no notification. `available` is not a statement of physical health. Importing model functions does not create result directories; the original import hashes and the read-only-import change are recorded separately in Thermal's `IMPORT_PROVENANCE.json`.

## Replay and comparison scope

Use the [common runner](COMPONENT_RUNNER.md), or:

```bash
python scripts/verify_thermal_saved_replay.py \
  --package-root /path/to/verified/HealthCar_Thermal \
  --output /path/to/new/thermal_replay.json \
  --runtime-output /path/to/new/thermal_runtime_results.jsonl
```

Output paths must be new and outside the package. Interrupted streams retain `.partial`. Source bindings record the original archive/file hashes and each segment's raw temperature start plus first/last snapshots.

The archived available reference uses retrospective evaluation eligibility: the future temperature span must be complete. Online inference cannot consult that future availability, so it also issues causal forecasts outside the archived evaluation subset. The summary counter `additional_forecasts_without_evaluation_target` means no eligible reference evaluation span; the target snapshot itself may still exist if an intervening temperature is missing. These extra forecasts are not new validation samples or evidence of accuracy.

Every archived available result must match the runtime (numeric absolute tolerance `1e-9`, exact metadata and flags). Separately, every snapshot's causal feature-quality state must match the original quality log. Legacy quality events are not treated as unavailable prediction references: a feature-quality event can coincide with an available delayed monitoring assessment. The runtime makes this distinction explicit.

See [12 November evidence](../reports/thermal_runtime_20261112/README.md). The original 10-second monitoring improvement remains below its 5% gate; the original successful forecast-horizon comparisons remain unchanged. There are no verified cooling-fault labels, pump/fan controls, overheating thresholds, RUL estimates or physical-failure probabilities. Final vehicle integration and independent Battery EV validation remain open. The [Charging inference boundary](CHARGING_RUNTIME.md) is also implemented.
