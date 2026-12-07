# HealthCar 3.0 — three-minute application demonstration

## Recording preparation

Use the actual browser, preferably full screen (F11). Close notifications and unrelated tabs. Use the current cockpit at http://127.0.0.1:8514/v3/ when the historical manual launcher is running; otherwise the standard cockpit on port 8513 is suitable for the synthetic product scenes. Select Road drive for moving motor signals and DC fast charge for the charging example. Do not expose the review token, private paths or credentials. If using recorded rather than live historical results, label them clearly.

## English narration and shot list

| Time | Screen and action | Narration |
|---|---|---|
| 0:00–0:20 | Vehicle overview, zoom to car and five systems | Electric vehicles depend on several interconnected systems. HealthCar is an IoT and predictive maintenance research prototype designed to bring component monitoring, early warnings and maintenance recommendations into one interface. |
| 0:20–0:45 | Digital twin; select battery then motor | The digital twin provides an interactive overview of the battery, motor, inverter, thermal and charging systems. Each component has its own measurements and monitoring view. Here, the vehicle overview uses explicitly labelled synthetic telemetry to demonstrate the driver experience. |
| 0:45–1:10 | Battery history, then Road drive motor history | The user can explore recent measurements, change the signal and time window, and export telemetry. The system separates current measurements from predictions, so the driver can understand the evidence behind a recommendation. |
| 1:10–1:35 | Predictions, then AI assistant and advisory history | The prediction workspace shows experimental short-horizon estimates and comparisons with a persistence baseline. The contextual agent examines available evidence and generates advisory messages. For example, a low state of charge leads to a charging recommendation, not a battery fault diagnosis. |
| 1:35–2:05 | Original research, expand Paderborn in integrated mode; show actual counts or the published acceptance report if runtime is unavailable | Behind the research workflow, historical datasets act as virtual sensors. Measurements travel through MQTT to validated storage and source-specific models. In our documented Windows rehearsal, thirty historical bearing measurements produced thirty model results, thirty agent decisions and two simulated inspection requests. All eight recorded-evidence checks matched. |
| 2:05–2:35 | Review page with completed decisions and MQTT acknowledgement, or published acceptance report if not running | The agent does not execute high-risk actions automatically. A human operator can approve or reject a simulated inspection request. In the recorded manual run, one approved action was acknowledged by the MQTT receiver and the rejected action remained unexecuted. Restart and delivery retry checks also passed. |
| 2:35–3:00 | Original research library and GitHub acceptance report, end at vehicle overview | HealthCar combines IoT communication, source-specific machine learning, a deterministic evidence-based agent and human oversight in one browser application. The prototype has been tested on historical research data; physical vehicle validation remains future work. Thank you. |

Target: three minutes including interface interactions. The narration is a script, not a video file. Read naturally and leave pauses for screen actions.

## Accuracy and privacy

- Do not claim the synthetic cockpit uses the original bearing models or live vehicle sensors.
- Show only the actual run status and recorded outcomes; if a new run differs, describe the documented 7 December run separately.
- The agent is deterministic, not an LLM. Approvals concern simulated tickets, not physical actuation.
- Classroom broker compatibility is not verified.
- Nine student-provided screenshots of the standard cockpit were reviewed visually; they do not independently show historical runtime acceptance.

[Acceptance evidence](../../iot/DEFENSE_ACCEPTANCE_2026-12-07.md) · [Native Windows setup](../../iot/DEFENSE_LIVE.md)
