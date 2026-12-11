# Defense live MQTT demonstration — candidate

## One-command Windows rehearsal

Start the local Windows Mosquitto service (port 1883). Use the previously prepared research environment (.venv-iot) and authorized Motor ZIP in Downloads. Docker is optional; append `-Docker` to the launcher only when choosing the Docker broker. Do not start both brokers on the same port. From the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_defense_live.ps1
```

Open http://127.0.0.1:8514/v3/#research and expand Paderborn. Port 8514 avoids the default cockpit on 8513. A new isolated evidence directory is printed. Do not overwrite previous acceptance artifacts.

## What to show

1. Vehicle overview: synthetic telemetry, five EV domains, illustrative digital twin.
2. Original research → Paderborn: actual historical laboratory bearing input, model results and contextual agent output from the bounded MQTT course run.
3. Receiver receipt counts: event, decision, advisory action, approval request, approved action.
4. Final summary: ACK before end of replay, inference restart parity, delivery retry parity. Require the runner's reported course_prefix_passed before claiming success.
5. Explain the automated approval fixture. No physical action takes place; this is not a human approval or a physical fault diagnosis. For a human review, use the separate [operator console](COURSE_APPROVAL.md) and manual run.

## Expected checks (previous run; not a fresh PASS)

The existing acceptance runner checks 30 historical records, 30 reference matches, two model notifications, 30 events, 30 decisions, 30 advisory action receipts, two pending approval requests before automated approval, and one acknowledged approved simulated action. It verifies numerical parity and retry idempotence. See [previous recorded run](COURSE_ACCEPTANCE_2026-11-30.md).

The cockpit reads isolated historical databases in SQLite read-only mode. Synthetic telemetry is not overwritten. The student-reported integrated manual run on 7 December matched all eight recorded-evidence checks with native Mosquitto. See [local acceptance evidence](DEFENSE_ACCEPTANCE_2026-12-07.md). Final run-specific browser capture is outstanding. The official classroom contract is still open. Do not publish private archives, local databases, or broker credentials.

## Validation checklist

- Run `python -m unittest discover -s iot/tests -p test_defense_course_evidence.py -v`.
- Run the launcher on the student computer and inspect the real output, screenshots and summary.
- Compare the cockpit counts to course-summary.json and receiver DB; inspect one actual agent decision.
- Check that the older cockpit still works and no private artifacts enter Git.
- Record the actual running cockpit for the requested three-minute video.

## Manual review mode (candidate)

Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_defense_live.ps1 -Manual`. Once `Manual review:` is printed, open http://127.0.0.1:8514/v3/review/ and enter the private token shown in the terminal. Review the two proposals with an audit label and reason; approve one, reject the other, and dispatch approved simulated tickets. The receiver must acknowledge the execution. Refresh to inspect the recorded outcome. This is not the automated acceptance mode. Never share the token or expose the local server publicly. The student-reported Windows manual evidence matched on 7 December; final run-specific visual capture remains pending.

## Acceptance sequence before submission

1. In the candidate branch, run the automatic mode and confirm 30 inputs, 30 results, two notifications, verified MQTT receipts and the green verified course replay status.
2. Stop it and start manual mode. Verify that two requests appear, approve one and reject one with distinct reasons.
3. Dispatch the approved simulated ticket. Require a receiver acknowledgement for exactly one execution. Refresh the page: approval must remain recorded; rejection must remain unexecuted. A second dispatch must not create another execution.
4. Check wrong-token and cross-origin rejection. The browser tests use isolated fixtures; only the archive-backed run can establish the live course demonstration.
5. Record the browser only after entering the private token; avoid showing the token, private paths, credentials or local databases in the video.
6. Keep the historical research metrics separate from synthetic cockpit forecasts. Do not claim official classroom contract acceptance without instructor verification.

### Three-minute recording

| Time | Screen |
|---|---|
| 0:00–0:25 | Vehicle overview and real-world maintenance problem; identify synthetic telemetry |
| 0:25–0:50 | Digital twin and component monitoring |
| 0:50–1:30 | Original research / Paderborn: historical inputs, model results and MQTT evidence |
| 1:30–2:15 | Local human review: approve one, reject one, dispatch and inspect ACK |
| 2:15–2:45 | Held-out thermal and charging metrics, model limitations |
| 2:45–3:00 | GitHub, reproducibility and no physical vehicle actuation |

The manual run may be prepared before recording; do not describe prepared outputs as newly produced on camera. Browser and Windows validation are required before release.

## Shareable evidence summary

In another PowerShell window at the repository root, substitute the exact Evidence directory printed by the launcher:

```powershell
.\.venv-iot\Scripts\python.exe -m iot.defense_evidence_export --run-dir "C:\path\to\course-run" --mode automatic
```

Use `--mode manual` after completing human review and dispatch. Share the JSON output, not the private token, SQLite files, archives, or console logs. RECORDED_EVIDENCE_MATCH means the recorded local counts and outcomes match the bounded demonstration; it does not prove physical EV validation or official classroom acceptance. Manual browser observation is still required.

### Native Windows Mosquitto (no Docker)

If the Mosquitto Windows service is already running locally on port 1883, use the direct launcher from the repository root after installing the documented dependencies:

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD"
.\.venv-iot\Scripts\python.exe -m iot.defense_live --manual
```

Omit `--manual` for automated fixture mode. The PowerShell wrapper now defaults to native local MQTT and checks TCP reachability before running the Python pipeline. The direct invocation above remains available. A reachable port is not proof of an MQTT protocol connection; the actual course runner verifies MQTT delivery and evidence. Keep the broker local and do not publish private credentials.
