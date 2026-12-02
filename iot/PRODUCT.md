# HealthCar product

Local browser application: driver overview at /, parked-use technical tools at /service.
Original historical research models and validation evidence remain separate.

[Product acceptance — 2 December 2026](PRODUCT_ACCEPTANCE_2026-12-02.md) · [Vehicle preflight](VEHICLE_PREFLIGHT.md) · [Course submission hub](../semester/README.md)

## Local acceptance

From the product worktree:
`powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_product_bench.ps1 -VerifySettings -RestartExisting -VerifyGateway -VerifyAdaptive`

The launcher checks unit tests, starts a loopback-only server on port 8513,
creates a fresh temporary bench database, verifies advisory settings and
notification episodes, checks the external adapter using synthetic JSONL,
and opens the site. Stop the bench with Ctrl+C. Old databases are preserved.
The external adapter fixture is a separate bench asset and becomes stale
when its finite stream ends; select bench-healthcar for the continuous feed.
Use -OriginalAll for separate bounded original-model research execution.
This does not establish live vehicle model compatibility.

## External telemetry bridge

`python -m iot.product_gateway --mapping verified-mapping.json --port 8513`
reads JSON Lines from stdin; use --input to read a finite JSONL file.
Provide HEALTHCAR_PILOT_TOKEN through the trusted local process environment.
Never publish credentials or expose this local server to the internet.

Each record has seq, timestamp (UTC Unix seconds from source), and measurements.
Example synthetic input:
```json
{"seq":1,"timestamp":1796198400,"measurements":{"soc_fraction":{"value":0.55,"unit":"fraction"},"pack_mv":{"value":374000,"unit":"mV"}}}
```
For live input use actual source timestamp, sequence and measurements.
The example mapping iot/product_gateway_bench.json is explicitly bench-only.
For an authorized physical exporter, create a separate reviewed mapping with
mode gateway, unique asset alias, actual field names, verified input units,
scale and offset for each supported normalized channel. Mapping is not a
validation of signal semantics or a license to assume unsupported channels.
The bridge rejects wrong units, invalid measurements and research-only channels,
omits missing fields, preserves source time and sequence, and sends no commands.
The server rejects conflicting duplicates and out-of-order records. Exact retries
are idempotent; the bridge currently fails on connection errors rather than
buffering or silently changing timestamps. Exporter sequencing must survive
restarts when reusing a database.

## Gateway-only local pilot

After stopping the bench, run on Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_product_live.ps1
```

The launcher opens the local browser after the server binds. With no exporter
the site shows unknown status and no measurements. It generates a private
ingestion token for that launch if one is not supplied, and never prints it.
For external ingestion, provision the same private HEALTHCAR_PILOT_TOKEN
(minimum 24 characters) to the trusted exporter and launcher beforehand.
Settings are disabled by default; use -EnableSettings only with a separate
private HEALTHCAR_OPERATOR_TOKEN. Optional -Profiles accepts reviewed rules.
The launcher itself never sends data.
The default database is ~/.healthcar/vehicle.sqlite3; override using --db.
This mode refuses bench/replay writes and refuses a database already containing
bench/replay samples. The website waits for an authorized exporter. Gateway
labels are still sender assertions, not verified vehicle identity.
The automated bench runs an isolated HTTP persistence test with a synthetic
gateway-shaped fixture, not the persistent pilot database.

## Remaining gates

- Vehicle-specific authorized read-only exporter / hardware and actual vehicle
  signal coverage have not been established. No CAN/OBD control is implemented.
- Gateway forecasts use experimental temperature trends and shadow regression, not a validated
  vehicle fault model. Source-specific historical ML results remain separate.
- Advisory settings and notification history work locally; the bench launcher
  deliberately creates a new database for each test. Production persistence,
  device authentication, encrypted transport, connection recovery, model
  calibration and physical validation remain open.
- The driver overview is informational only; motion detection and enforced
  parked-state gating are not implemented. Do not interact while driving.

## Adaptive prediction (experimental shadow mode)

The service Prediction & Agent panel now exposes a separate `ml_shadow` result for each normalized signal. A direct ridge regression fits the current level and previous change to a 30-second future change using only completed targets. The most recent eight chronological forecast origins are evaluated against last-value persistence; no estimate is exposed unless MAE improves by more than 10%. A zero-error persistence baseline, stale readings, insufficient contiguous history, unsupported cadence, or out-of-bounds estimates suppress the prediction. Recent evaluation origins can overlap, and this small rolling backtest is not independent validation. The model uses at most 120 observations and approximately regular 1–15 second sampling; actual evaluation target timestamps must be within 1.5 seconds of the horizon. No historical assets are used for online training. No new model output triggers an alert or vehicle command. Existing temperature trend and advisory rules remain separate. Vehicle-specific operational context, independent validation and calibrated fault models are still required before promoting shadow forecasts to maintenance decisions. The standard bench launcher runs the new regression tests automatically.
