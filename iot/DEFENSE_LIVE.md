# Defense live MQTT demonstration — candidate

## One-command Windows rehearsal

Start Docker Desktop. Use the previously prepared research environment (.venv-iot) and authorized Motor ZIP in Downloads. From the repository root:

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

The cockpit reads isolated historical databases in SQLite read-only mode. Synthetic telemetry is not overwritten. The new launcher and browser projection need a fresh Windows and browser validation before merging. The official classroom contract is still open. Do not publish private archives, local databases, or broker credentials.

## Validation checklist

- Run `python -m unittest discover -s iot/tests -p test_defense_course_evidence.py -v`.
- Run the launcher on the student computer and inspect the real output, screenshots and summary.
- Compare the cockpit counts to course-summary.json and receiver DB; inspect one actual agent decision.
- Check that the older cockpit still works and no private artifacts enter Git.
- Record the actual running cockpit for the requested three-minute video.

## Manual review mode (candidate)

Run `powershell -NoProfile -ExecutionPolicy Bypass -File .\\iot\\run_defense_live.ps1 -Manual`. Once `manual_ready` is printed, open http://127.0.0.1:8514/v3/review/ and enter the private token shown in the terminal. Review the two proposals with an audit label and reason; approve one, reject the other, and dispatch approved simulated tickets. The receiver must acknowledge the execution. Refresh to inspect the recorded outcome. This is not the automated acceptance mode. Never share the token or expose the local server publicly. Full Windows/browser verification remains pending.
