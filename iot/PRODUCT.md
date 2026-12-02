# HealthCar product — first working integration

Two modules in the existing local web application: Monitoring and Prediction & Agent.
The original historical research pipeline, models and evidence are unchanged.

## Local bench

From a separate worktree, run `powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_product_bench.ps1`.
Uses the existing HealthCar-IOT virtual environment, runs unit tests, starts a new
loopback-only server on port 8508 with a unique temporary database, opens the browser,
sends seven synthetic frames and checks the SOC and thermal assessments immediately.
Readings become stale 30 seconds after the final fresh frame. This is intentional.
Close the server console to stop it; choose a different port if already occupied.

## Vehicle adapter contract

The adapter is not included. It must map authorized read-only vehicle data to
normalized channels with correct units, source identity and timestamps.
POST /api/telemetry on 127.0.0.1:8508 with Content-Type: application/json and
Authorization: Bearer followed by the configured HEALTHCAR_PILOT_TOKEN.
Example structure (replace timestamp with current UTC Unix seconds and use real
measurements, not the illustrative numbers):

```json
{"asset":"vehicle-001","mode":"gateway","seq":1,"timestamp":1796198400,"signals":{"battery_soc_pct":55,"battery_voltage_v":374}}
```

Only send channels actually available; see CHANNELS in vehicle_pilot.py.
Sequence and source time must increase for each asset/mode. Exact duplicates
are idempotent; conflicting or out-of-order data are rejected.
The server binds only to loopback; the adapter must run locally. Do not expose
this prototype or its token to the internet. No vehicle commands.

GET /api/state returns per-asset observations, history, experimental temperature
forecasts and deterministic advisory assessments. Missing or stale data must not
be treated as healthy. Profiles are explicit per asset and mode; no default
physical vehicle operating limits are assumed. The included profile is bench-only.
A charge target is a preference, not a fault threshold.

## Scope and open gates

- Normalized telemetry ingestion, monitoring and configurable advisory comments.
- Experimental local temperature trend; not the original frozen research ML.
- No trained fault classifier for arbitrary gateway data, no LLM, no persistent
  notification lifecycle, no production authentication or transport security.
- Next: original source-specific ML integration in a clearly separate historical
  mode; compatible vehicle signal mappings, calibration, and independent physical
  validation before any vehicle-specific model deployment.
- No evidence of real-vehicle connection or safety certification.
