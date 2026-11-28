# HealthCar-IOT — defense demonstration runbook

## Preparation

Use the existing Windows checkout, .venv-iot, Docker Desktop, original Motor ZIP in Downloads, and completed validation-full-v1. Keep the full acceptance folder intact. Rehearse the small fresh replay before the defense. The demo does not require internet once dependencies, archives and Docker image are present.

### Terminal A — completed research dashboard

From repository root:

    $env:PYTHONPATH = "$PWD\src;$PWD"
    $env:HEALTHCAR_IOT_ACCEPTANCE_DIR = "$PWD\validation-full-v1"
    .\.venv-iot\Scripts\python.exe -m streamlit run iot/dashboard.py --server.address 127.0.0.1 --server.port 8502

Open http://127.0.0.1:8502. If already running, leave it open. This dashboard reads completed historical evidence; it is not a live vehicle or live sensor feed.

### Terminal B — fresh bounded demonstration

Start Docker Desktop if needed. From repository root:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_demo.ps1

The script runs a new Paderborn 30-record prefix through the real local Mosquitto broker, subscriber, SQLite, original model runtime, reference comparison and restart parity. Every invocation creates a unique demo directory. Expected counts are 30 inputs, 30 available outputs, 30 reference matches, 2 model notifications, restart parity true. These are previously observed prefix counts, not a claim that the new invocation has already passed. The wrapper checks all of them before printing DEMO PREFIX PASS. No modifications to the validated full collection.

Optional: after the prefix passes, open its separate DB in a third terminal using the exact path printed by the script:

    $env:PYTHONPATH = "$PWD\src;$PWD"
    Remove-Item Env:HEALTHCAR_IOT_ACCEPTANCE_DIR -ErrorAction SilentlyContinue
    $env:HEALTHCAR_IOT_DB = "<printed demo SQLite path>"
    .\.venv-iot\Scripts\python.exe -m streamlit run iot/dashboard.py --server.address 127.0.0.1 --server.port 8503

Select fresh evidence mode and Motor. The overview should show 30 measurements/results and 2 notifications. Inspect AI Agent history for recorded notification events. The optional demo UI is separate from the full dashboard.

## Suggested 5-minute demonstration

| Approximate time | Show | Say |
|---|---|---|
| 0:00–0:40 | Architecture | Our virtual sensors replay real historical research measurements through MQTT. The five domains are separate research assets. |
| 0:40–1:20 | Overview | All eight historical source gates passed, with 900,033 input events and 934,836 model outputs. These are integration counts, not accuracy. |
| 1:20–2:00 | Battery / Monitoring / nasa_B0018 / Lab SOH / 1 cycle | At cycle 132, relative laboratory SOH is 72.294 percent; the next-cycle forecast is 72.082 percent. Show telemetry and provenance. |
| 2:00–2:50 | Inverter / AI Agent / igbt_Device5__1 / conditional Vce monitoring / 0 | The agent records notification, continued review, reassessment and subsided signal. No physical repair is inferred. |
| 2:50–3:30 | Motor, Thermal and Charging | Show vibration forecast, coolant temperature forecast and charging technical termination-code probability. These are task-specific outputs, not vehicle-wide failure probabilities. |
| 3:30–4:30 | Terminal B summary (start earlier if needed) | A new bounded run publishes historical records and computes model results, then verifies numerical references and restart parity. |
| 4:30–5:00 | History / JSON export | Each result includes source identity, model, timestamp, decision and evidence. The user receives informational advice, not autonomous vehicle control. |

Start the bounded demo before the talk if the rehearsal indicates that the classroom time is insufficient. If it fails, say so, use the existing full acceptance report and show the already verified dashboard rather than claim a fresh PASS. The existing full run remains valid. Keep a local copy of the report and screenshots for a browser or Docker issue.

## Important limitations

The agent is a deterministic contextual advisory policy with a five-result window, not an LLM. The Paderborn example is laboratory bearing classification, not physical EV motor diagnosis. All forecasts and notifications preserve the source-specific original model scope. The bounded replay is not a replacement for the full acceptance gate. The Windows rehearsal passed as documented below.

## Windows rehearsal — 28 November 2026

User-supplied terminal output on revision 762c951: Mosquitto container running, source paderborn, run_id fac40927c2354b8f86baad0528cfdc7c, 30 received, 30 available results, 0 unavailable, 30 reference matches, 2 notifications, 0 additional causal forecasts, absolute tolerance 1e-9, status prefix_passed, restart_parity true. The wrapper printed DEMO PREFIX PASS. This is a separate fresh bounded run, not a new full acceptance. Optional demo dashboard on port 8503 was not manually exercised in this rehearsal.

CI on 762c951: IoT smoke and research integrity passed on push and PR (46145058326, 46145058321, 46145052297, 46145052345).
