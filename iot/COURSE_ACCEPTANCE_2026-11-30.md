# Course prefix acceptance — 30 November 2026

Evidence source: student-supplied Windows PowerShell transcript, revision 341b16a41d059b7fac8b4e5ef8e2c5c8877e2c1d (branch latest at the time of review; the transcript does not include a direct git rev-parse). This is a transcribed run summary, not an independently inspected local database or log archive.

Original Motor archive SHA-256 verified: d9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472.

```json
{
  "status": "course_prefix_passed",
  "run_id": "325f2949634743f9a4c6ffba33fc9c64",
  "scope": "30-record historical Paderborn prefix",
  "live_ack_before_replay_end": true,
  "prefix": {
    "source": "paderborn",
    "received": 30,
    "results": 30,
    "available": 30,
    "unavailable": 0,
    "notifications": 2,
    "reference_matches": 30,
    "additional_causal_forecasts": 0,
    "numeric_atol": 1e-9
  },
  "receipts": {
    "event": 30,
    "decision": 30,
    "action": 30,
    "approval_request": 2
  },
  "inference_restart_parity": true,
  "delivery_retry_parity": true,
  "automated_approval_test": true,
  "manual_operator_browser": false,
  "classroom_contract_verified": false,
  "elapsed_seconds": 46.188
}
```

Result: simultaneous archive-backed bounded course loop PASS. The acceptance runner checks one approved simulated execution and no rejected or duplicate execution before reporting success. Human approval was exercised by an automated fixture, not by a human operator. 30 reference matches establish numerical parity, not 100% detection accuracy.

Remaining: actual manual browser rehearsal, official classroom contract/access, timed three-minute presentation, updated binary report/slides and video. Full original historical 8/8 acceptance is a different earlier run, not a full course-sidecar replay.
