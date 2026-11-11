# Inverter capture-feature integration — 11 November 2026

Base commit: `eb26d9692b1662fe1ee8e5e1543ae1f572e48475`.

`IGBTSessionRuntime` connects both frozen Inverter tasks to `healthcar.component_result.v1`: conditional current Vce monitoring and a nominal 60-second Vce forecast. Inputs are the original pre-audited capture features. This is a laboratory inference integration; it does not alter model selection, calibration or EV acceptance.

## Evidence

| Check | Result |
|---|---|
| Source cohort | 622 retained captures, 4 physical IGBTs, 7 sessions |
| Runtime/reference results | All 1,244 match; exact metadata/text/flags, absolute numeric tolerance 1e-9 |
| Available results | 1,196: 622 monitoring + 574 forecasts |
| Unavailable results | 48 original insufficient-history forecasts |
| Notifications | 16, unchanged |
| Existing Inverter execution verifier | 109 checks passed |
| Root tests | 347 passed: 277 existing + 70 Inverter regression cases |
| Full offline runner | All 10 steps passed |

- [inverter_replay.json](inverter_replay.json): counts, exact input/model hashes and computed-stream SHA-256.
- [runtime_examples.json](runtime_examples.json): actual monitoring, notification, warmup and forecast responses.
- [run_summary.json](run_summary.json): full common-run evidence with package/code hashes; local prefixes replaced by `<repository>` and `<run_directory>`.
- [Runtime contract and reproduction](../../docs/INVERTER_RUNTIME.md).

The standalone replay and the common-run Inverter stage produced identical counts and JSONL hashes. The original package ZIP was verified against the repository package registry before extracting source bindings and artifact hashes. The read-only runtime verifier checks the cohort, task cards, execution protocol, reference stream and all four model files before deserialization. Reference events are comparison targets, never inference inputs.

## Runtime behavior

Each instance binds an original device, source member and session clock origin. Source mismatches never touch the instance state. Missing or malformed measurements, unsupported waveform flags, bad clocks and stale/future controller settings yield explicit unavailable results. Rejected data clears causal history and the active episode while preserving clock high-water and notification cooldown. Forecasts use the adapter's own last three valid observations, not caller-supplied lags or future fields.

Both task results commit together: if either model fails, returns malformed/nonfinite output or overflows its interval, both branches' state is restored and no successful pair is emitted. The original selected models, residual thresholds, episode rules, configuration-change behavior and recommendations are retained.

Importing `train_inverter_models.py` previously tried to create a result folder immediately and failed in a source-only checkout. Folder creation now occurs inside training `main()`; numerical functions and fitted artifacts are unchanged. Original import hashes and the subsequent source change remain separately recorded in `IMPORT_PROVENANCE.json`. Regression tests verify read-only import without generated data directories.

Tests also cover each missing feature, invalid scalar/identity types, per-device/session isolation, duplicate/reversed clocks and repeated captures, gaps, context freshness, controller-configuration changes, episode closure/cooldown, internal causal lags, input immutability, fold/calibration rejection and atomic failure rollback.

## Remaining scope

Four thermally overstressed laboratory IGBTs do not establish whole-EV inverter diagnosis, RUL or calibrated failure probabilities. The original weak monitoring improvement and persistence-selected forecast outcome remain unchanged. Evaluation targets retain their original 48–72-second matching window around the nominal 60-second horizon. Battery independent-EV validation and final vehicle integration remain open. The next engineering step is the Thermal inference boundary.
