# HealthCar 3.0 — local Windows historical MQTT acceptance (7 December 2026)

## Provenance and scope

Student-reported terminal and browser evidence from the integrated defense candidate. The student restored the Python environment and original Motor research package and used the native Mosquitto Windows service instead of Docker. The checkout was updated to `df6f6b1f1646f8dc6e8ef69db45080532b17aec5` before the rehearsal; the final export does not independently attest its commit SHA.

The final manual evidence export is for run `68fd8a381b544897a6a1bc88eb33d095`. This is distinct from the earlier incomplete export for run `9612abe53116402fa692e2b29062496d`; do not combine their counts. The student also reported the browser message "1 simulated executions acknowledged by MQTT receiver." The message itself does not identify a run, so the final export is the basis for the final run's persisted execution counts. No private token, original archive, raw database or local filesystem path is included.

## Final reported export

```json
{
  "scope": "Local recorded historical Paderborn evidence; not physical EV or classroom acceptance",
  "mode": "manual",
  "status": "RECORDED_EVIDENCE_MATCH",
  "run_id": "68fd8a381b544897a6a1bc88eb33d095",
  "counts": {
    "received": 30,
    "results": 30,
    "notifications": 2
  },
  "receipts": {
    "event": 30,
    "decision": 30,
    "action": 30,
    "approval_request": 2,
    "approved_action": 1
  },
  "checks": {
    "run_identity_present": true,
    "historical_counts": true,
    "receiver_inventory": true,
    "ack_before_replay_end": true,
    "inference_restart_parity": true,
    "delivery_retry_parity": true,
    "approval_outcomes": true,
    "mode_and_acceptance": true
  },
  "classroom_contract_verified": false,
  "manual_browser_observation_required": true
}
```

## Interpretation

All eight recorded-evidence checks matched. The exporter checks the recorded counts, parity flags, one approved/executed and one rejected/unexecuted simulated action, and manual mode. This is a bounded historical laboratory bearing run, not a full eight-source revalidation, physical EV diagnosis, or official classroom broker acceptance. The final export is student-supplied evidence, not an independently reproduced run. Manual visual observation is still required; the student reported the acknowledgement message but no final run-specific screenshot is attached.

## Candidate CI

At `df6f6b1`, [IoT smoke tests](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47783617690), [research integrity](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47783617918) and [browser acceptance](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47783617764) passed. IoT suite: 117 tests, 113 passed, four skipped. The browser suite uses fixtures; it is distinct from the student's historical run.

## Reproduce on Windows without Docker

With the prepared Python environment, authorized Motor archive in Downloads, and an already running local Mosquitto broker on port 1883, from the repository root:

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD"
.\.venv-iot\Scripts\python.exe -m iot.defense_live --manual
```

Use the local review page, approve one request, reject the other with reasons, dispatch and inspect the ACK. Use the exact evidence directory printed by the launcher for the exporter. See [integrated demo guide](DEFENSE_LIVE.md). Do not expose the local broker or review token publicly.

Remaining: capture run-specific UI evidence and the actual three-minute recording, verify the instructor's classroom contract if required, and publish the final approved report/presentation.
