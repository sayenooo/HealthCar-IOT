# HealthCar 3.0 test report

Environment: Linux, Python 3.12.16, Playwright 1.62.0 and headless Chromium 158. The two MQTT integration tests used local aMQTT 0.12.2 over loopback. All pilot and research fixtures used dedicated temporary paths.

| Verification | Result |
|---|---|
| Original research regression suite | 832 passed |
| Iteration 19 frozen-evidence audit | Eight stored evidence files checked |
| IoT, course and product regressions | 104 passed, four archive-dependent skips |
| Playwright browser acceptance | Eight functional scenarios plus five screenshot captures in one presentation test, all passed |
| Standard-library-only Python launcher | Served the cockpit and ingested both synthetic scenarios |
| Static checks | JavaScript syntax, Python compilation and Git whitespace checks passed |

## Browser coverage

| Workflow | Verified behavior |
|---|---|
| Desktop and mobile navigation | All 13 pages, active navigation, browser Back, five cutaway hotspots, responsive layouts at 1440 px and 390 px, overview at 320 px, and light-mode persistence |
| Classic fallback | Existing driver and service HTML remain served, and unknown cockpit resources return an error |
| Simulation and monitoring | Independent Road drive and DC fast charge streams, persistent source selection, measured samples, selected time window, chart and table, source-labeled CSV download |
| Predictions and assistant | Component filtering, numeric rolling errors and persistence evidence, contextual response to the thermal prompt |
| Advisory history | Open and resolved episodes, component/lifecycle filters, episode details and no-match state |
| Vehicle settings | Invalid-token rejection, correct-token save, rule readback after reload, and cleared token field |
| Connection and failure handling | Browser polling pause/resume, manual refresh, induced telemetry/advisory/research API outage, and recovery |
| Gateway-only mode | Empty startup, reject bench ingestion, distinguish stale and fresh gateway fixture readings, disable operator settings by default, and omit unprovided component signals |
| Original research | Eight studies, component filter, published held-out values, bounded-run status and drill-down using a temporary research fixture; database bytes remained identical |

Windows execution of the PowerShell wrapper is unverified. The Linux tests executed the Python entry point the wrapper invokes. The four skipped IoT tests require original Inverter, Thermal, Charging, and Battery ZIPs. Original frozen models were not replayed for this release, and bounded-run browser integration used a constructed historical fixture. No physical vehicle was used.

## Reproduce

Run from the repository root:

```bash
python -m pip install -r requirements-integration.txt -r iot/requirements.txt playwright
python scripts/run_iteration19_release_audit.py
python -m pytest -q
PYTHONPATH=src:. python -m unittest discover -s iot/tests -v
python -m playwright install chromium
HEALTHCAR_SCREENSHOTS=./screenshots python -m unittest discover -s iot/v3/tests -v
```

For the two opt-in MQTT tests, start the local broker with `docker compose -f iot/compose.yaml up -d` and rerun the IoT suite with `HEALTHCAR_MQTT_E2E=1`. Set `HEALTHCAR_CHROMIUM` to an existing Chromium executable to bypass browser download. Set both an output directory and `HEALTHCAR_SCREENSHOTS` when capturing presentation images.
