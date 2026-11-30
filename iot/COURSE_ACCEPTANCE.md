# M15 — bounded simultaneous archive-backed acceptance

The first bounded archive-backed run passed on 30 November; see [transcribed evidence](COURSE_ACCEPTANCE_2026-11-30.md). The original 8/8 historical acceptance is preserved separately.

From Windows PowerShell in the repository root, with Docker Desktop running, the existing .venv-iot and original authorized Motor ZIP in Downloads:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_course_acceptance.ps1

Use a fresh isolated local broker configuration; clear all HEALTHCAR_COURSE_MQTT_* and HEALTHCAR_COURSE_ALLOW_SHARED variables first. The script creates a new ignored course-live-* directory, retains logs and never overwrites the previous full acceptance. It installs the updated IoT requirements.

The gate starts subscriber, inference, course receiver and sender before publishing 30 historical Paderborn records. It requires at least one acknowledged advisory while fewer than 30 inputs have arrived, verifies all 30 frozen-model results against the original archive, and expects 30 event, 30 decision, 30 advisory and 2 approval request receipts. It reruns inference and retransmits all messages to verify parity/deduplication, restarts the receiver, then exercises approve/reject using explicitly automated test decisions. One simulated execution must be acknowledged; a rejected one must not execute. Approval state is checked after reopening the database.

Success is course_prefix_passed, not full eight-source acceptance, human browser acceptance or instructor contract acceptance. A failed gate writes diagnostics; never rename a failed run to PASS. For a separate manual operator rehearsal, use a fresh run (do not reuse the already decided fixture tickets) and the course operator instructions. The runner stops its own workers; Mosquitto remains running.

A separate [scoped manual browser rehearsal](COURSE_MANUAL_2026-11-30.md) passed. Open gates: official classroom contract, timed demo and final exports/video.

## Manual browser rehearsal

Run the same script with -Manual. The new isolated course-live-* directory ends in manual_ready with two pending approval requests. All worker processes are stopped on return, so restart the receiver separately using the printed run ID and its course-receiver.sqlite3. Use the operator console from COURSE_APPROVAL.md. Approve one, reject the other, then dispatch. Verify one acknowledged simulated execution and one rejected unexecuted request. Do not use the already-decided automated acceptance database. The manual_ready summary is not manual PASS.
