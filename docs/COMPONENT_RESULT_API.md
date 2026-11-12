# Task-aware component result API

`healthcar.component_result.v1` is a Python/JSON result interface for the existing research components. It normalizes completed model results. It does not run raw sensor inference, expose an HTTP service, connect to OBD-II, combine physical assets, or establish vehicle validation.

## Use from Python

With `src` on the Python path:

```python
from healthcar.component_results import adapt_result, unavailable_result, ResultInputError

result = adapt_result(existing_component_event)
print(result['status'])                  # available or unavailable
print(result['observation'])             # current measurement, where supplied
print(result['prediction'])              # estimate, kind, target, units and horizon
print(result['decision']['recommendation'])

missing = unavailable_result(
    task='voltage_monitoring',
    asset_id='actual-source-asset-id',
    source_id='actual-recording-id',
    evidence_domain='the actual measurement source',
    horizon=0,
    reason='missing_input',
    as_of=None,                          # source time unknown; never made up
)
```

`available` means the source supplied an interpretable research estimate. It does not mean the component is healthy or the method passed EV acceptance. `unavailable` has a reason, null prediction/interval/probability, no review notification, and an explanation. A supported measurement already present in a warmup event is retained; it is not turned into a prediction.

Malformed or unsupported records raise `ResultInputError`. The caller must surface this as an input/contract error, not substitute zero risk or a healthy result. The factory requires a known task, real source identifiers and an explicit supported horizon; it supplies no model or numerical evidence.

## Field meanings

| Field | Meaning |
|---|---|
| `identity` | Original component, asset ID, source ID, asset type and evidence domain; never merged |
| `timing.as_of` | Original assessment/issue clock; original clock basis retained |
| `timing.forecast_issued_at` | Original forecast origin when supplied; may precede a later monitoring assessment |
| `observation` | Measured value, its role and measurement time; never a predicted value |
| `prediction` | Original estimate and uncertainty metadata, task-specific kind, target, unit and horizon |
| `event_probability` | Defined charging-session termination-code probability only |
| `physical_failure_probability` | Always null for the currently supported research streams |
| `decision` | Original review/notification flags and owner-facing recommendation |
| `scope` | Research-only; full integration false; component acceptance unchanged |

No timezone is invented for source-local timestamps. Elapsed seconds, recorded discharge cycles and timestamp strings remain distinct clocks. The adapter checks issue/target/history ordering within a record; it is stateless and does not prove inter-record chronology or freshness relative to wall-clock time.

## Supported tasks

| Component / task | Prediction kind / horizon | Meaning of source `observed` |
|---|---|---|
| Battery voltage monitoring | Current expectation / 0 s | Current completed-window pack voltage |
| Battery lab SOH | Future indicator / 1, 5, 10 recorded cycles | **Measured SOH at forecast origin**, not future truth |
| Motor bearing monitoring | Current classification / 0 s | Not supplied; documented labels stay out of the issued event |
| Motor vibration | Future indicator / 300 s | Not supplied |
| Inverter Vce monitoring | Current expectation / 0 s | Current measured bench Vce |
| Inverter Vce forecast | Future indicator / nominal 60 s | Not supplied; the source's evaluated matching window remains 48–72 s |
| Thermal monitoring | Current expectation / 0 s | Current coolant-inlet temperature; original forecast issue time retained |
| Thermal forecast | Future indicator / 30, 60, 120 s | Not supplied |
| Charging current monitoring | Current expectation / 0 s | Current signed current; negative current is not made positive |
| Charging current expectation | Future indicator / 0.1 s | Not supplied |
| Charging session risk | Event probability / 30 min | Not supplied |

These are eleven result tasks for the project's ten A/B research branches: charging A emits both an expectation and its subsequent monitoring assessment. Exact task names, targets, units, asset types, clock bases and accepted quality states are defined in `src/healthcar/component_results.py`. Unknown tasks, extra fields or mismatched semantics are rejected rather than guessed. A future component revision must extend the contract deliberately.

The charging definition is preserved exactly: reported technical session termination within 30 minutes, not physical component failure. Its duplicated legacy probability and estimate must agree. SOH, Vce, vibration and temperature predictions are never converted into physical failure probabilities.

## Run on saved streams

The [common component runner](COMPONENT_RUNNER.md) now executes the task-aware adapter after the original interface check and writes `adapted/summary.json` plus bounded representative examples. The default stores no additional full-size event copy.

For selected files, use:

```bash
python scripts/adapt_component_outputs.py \
  --input /path/to/first_component_events.jsonl \
  --input /path/to/second_component_events.jsonl \
  --output-dir /path/to/new-adapter-output
```

Add `--write-events` to save a separate normalized JSONL for each input. Inputs are never changed or merged; a fresh output directory is required. Summaries include exact source hashes, deterministic normalized-stream hashes, counts and the components actually supplied. A selected-file pass only covers those files; it does not imply all five components ran.

Malformed records produce a failed summary with the input filename and line number. A failed output stream keeps the `.partial` suffix; do not consume it as complete. Successful earlier files do not turn the overall failed run into a pass.

## Evidence and remaining work

See the [7 November adapter verification](../reports/result_adapter_20261107/README.md). The test fixtures contain unmodified representative records with source-file hashes and line numbers; manufactured invalid values are used only in input-rejection tests.

The [Battery voltage runtime](BATTERY_RUNTIME.md), [Motor laboratory runtimes](MOTOR_RUNTIME.md), [Inverter capture-feature runtime](INVERTER_RUNTIME.md) [Thermal snapshot runtime](THERMAL_RUNTIME.md) and [Charging runtimes](CHARGING_RUNTIME.md) now connect their frozen models to this contract. The selected component entry points now preserve their required inputs and per-source history; Battery laboratory SOH and NC2023 validation remain separate paths. Live measurements, freshness limits and final vehicle acceptance remain separate work. The source models, fitted parameters, thresholds and research acceptance results are unchanged.
