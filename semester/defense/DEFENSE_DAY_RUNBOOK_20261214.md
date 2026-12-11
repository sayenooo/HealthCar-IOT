# Defense day — 14 December 2026 | HealthCar 3.0

## Before the presentation (not part of three minutes)

1. Use the CI-approved defense checkout. Do not update or install packages immediately before presenting. Keep RC1 (`3067c630`) as the fallback.
2. On Windows, ensure the existing native Mosquitto broker is running locally on port 1883, the prepared .venv-iot exists, and the exact authorized Motor ZIP from components/research_packages.json is in Downloads. No Docker, account, cloud or internet required once dependencies and archive are present.
3. Double-click `Start-HealthCar.cmd` in the repository root. Alternatively run `Start-HealthCar.cmd -CheckOnly` from a terminal for a non-replay preflight. This checks imports, file presence and TCP reachability, not archive integrity or MQTT protocol acceptance. The actual runner validates the historical data and protocol.
4. Wait for the printed "Manual review:" URL. Open the review page and enter the private token before sharing the screen; keep the console and local broker running. Do not show the token. Open the overview and research tabs.
5. Verify two pending requests. Do not approve them yet if presenting a live decision. Run a separate rehearsal beforehand, not the presentation run.
6. Download the [recorded browser demo](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47791241068/artifacts/16047186468) before artifact expiry and check playback. It uses synthetic cockpit scenes and published historical evidence, not a newly recorded live MQTT run.

## Three-minute presentation including live interaction

Three slides; timings include clicks. Use the separate three-minute recording script if the instructor requests a standalone demo video. Do not play a full three-minute video within a three-minute presentation.

| Time | Show | English narration |
|---|---|---|
| 0:00–0:30 | Slide 1: Problem and five EV components | Electric vehicles rely on several interconnected components. Unexpected degradation can increase maintenance costs and downtime. HealthCar is a research prototype that combines component monitoring, predictive models and maintenance recommendations in a single interface. |
| 0:30–1:05 | Slide 2: Virtual sensors → MQTT → ML → agent → human review | Historical datasets act as virtual sensors. Measurements travel through MQTT to source-specific models. The contextual agent observes, analyzes, decides, acts and reassesses. It uses evidence and deterministic policies, not a large language model. Higher-risk simulated actions require human approval. |
| 1:05–1:25 | Slide 3: Open prepared cockpit, overview and component hotspot | This is the unified HealthCar cockpit. The vehicle overview uses clearly labelled synthetic telemetry. The historical research pipeline is separate. |
| 1:25–1:55 | Original research → Paderborn; inspect actual live run counts | Here are the historical bearing measurements processed through the local MQTT pipeline. The interface shows model outputs, agent decisions and receiver receipts. |
| 1:55–2:35 | Operator review: approve one with reason, reject one, dispatch and inspect ACK | I approve one simulated inspection ticket and reject the other. Only the approved action should be executed and acknowledged by the MQTT receiver. The rejected action must remain unexecuted. |
| 2:35–3:00 | Return to Slide 3; evidence and limitation | Our documented historical replay processed over nine hundred thousand measurements. The bounded manual rehearsal matched eight evidence checks. HealthCar demonstrates a complete IoT and AI integration; physical vehicle and classroom broker validation remain open. Thank you. |

If the live counts differ from the prior 30/30/2 and receipt inventory, describe actual outcomes, not expected results. Say "should" until confirmation appears. Do not claim new acceptance without the actual ACK and evidence.

## Fallback (explicit, never silent)

- If local historical replay is unavailable, double-click `Start-Cockpit.cmd`. This opens the synthetic product only. Show the [7 December documented acceptance](../../iot/DEFENSE_ACCEPTANCE_2026-12-07.md), say it is recorded evidence, and explain the approval workflow.
- If the website fails, show the prepared local video excerpt or screenshots and the published acceptance report. No claim of a fresh live run.
- If the instructor requires an official classroom broker, the local rehearsal is not equivalent. Obtain the official contract and access; do not enter credentials into public files.

## After the demonstration

Export the exact new run with the prepared environment, using the Evidence directory printed by the launcher:

```powershell
.\.venv-iot\Scripts\python.exe -m iot.defense_evidence_export --run-dir "<printed evidence directory>" --mode manual
```

Require RECORDED_EVIDENCE_MATCH with all eight checks. Collect screenshots after authentication without private paths, credentials or tokens. The exporter is scoped to recorded local evidence.

## Troubleshooting

| Message | Action |
|---|---|
| Missing .venv-iot / imports fail | Restore the previously prepared environment; see iot/README.md and requirements-integration.txt. No automatic dependency changes. |
| Authorized Motor ZIP missing | Place the exact original archive in Downloads or pass -Packages with the folder. Do not rename unrelated data. |
| No TCP listener at localhost:1883 | Start the existing Mosquitto service using Windows Services if permitted. Do not change broker binding or security configuration. |
| Cockpit port occupied | Stop the previous cockpit or use `Start-HealthCar.cmd -Port 8515`. |
| Replay failed | Inspect the isolated evidence directory; do not overwrite it. Use labelled fallback if necessary. |

Local ports are not a security attestation; use only an isolated trusted broker and no physical actuation.
