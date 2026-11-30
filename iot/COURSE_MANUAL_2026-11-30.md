# Manual operator browser rehearsal — 30 November 2026

Status: PASS_SCOPED for the local human approval workflow, based on student-supplied PowerShell transcript and before/after browser screenshots. Local databases and broker logs were not independently inspected in this review. Revision at preparation: efc7a8dc70e0bc64753a0961ad5220c8fb842b3b.

## Fresh manual preparation

- Run ID: fd5fbf5430f94d03943eee556db124f9.
- Paderborn historical prefix: 30 inputs, 30 available model results, 30 reference matches, 2 notifications.
- 30 event, 30 decision, 30 advisory action and 2 approval request receipts.
- Live ACK before replay ended, inference restart parity and delivery retry parity: true.
- Preparation elapsed time: 43.484 s; status manual_ready. This is distinct from the earlier automated approval run.

## Browser observations

The initial localhost:8504 screenshot shows two pending requests. The subsequent screenshot shows:

| Request ID prefix | Operator decision | Recorded reason | Simulated execution |
|---|---|---|---|
| eac207566707 | approve | Evidence reviewed. Simulated inspection approved. | acknowledged |
| 52cc9a4384df | reject | Insufficient evidence. Additional observations required. | not executed |

Both decisions are labeled Test Operator. Pending approvals: 0. The final dispatch response reports 0 simulated executions acknowledged while the approved request remains acknowledged; no additional execution is reported. This demonstrates the expected local UI behavior after manual decisions. The screenshot does not independently establish the full broker/database history or browser restart persistence. The earlier automated test verifies persistence and deduplication separately.

The operator actions are rehearsal decisions on simulated tickets, not real maintenance authorization or independently confirmed faults. No physical actuation or authenticated classroom operator identity is claimed.

Remaining: official instructor contract and shared broker acceptance, timed pitch/video, final document exports, and any required fresh dashboard rehearsal. Do not claim an awarded grade or full classroom acceptance.
