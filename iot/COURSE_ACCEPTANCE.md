# M15 — bounded simultaneous archive-backed acceptance

This is a new acceptance runner; it has not yet been executed against the original Motor archive in this branch. The original 8/8 historical acceptance is preserved separately.

From Windows PowerShell in the repository root, with Docker Desktop running, the existing .venv-iot and original authorized Motor ZIP in Downloads:

    powershell -NoProfile -ExecutionPolicy Bypass -File .\iot\run_course_acceptance.ps1

Use a fresh isolated local broker configuration; clear all HEALTHCAR_COURSE_MQTT_* and HEALTHCAR_COURSE_ALLOW_SHARED variables first. The script creates a new ignored course-live-* directory, retains logs and never overwrites the previous full acceptance. It installs the updated IoT requirements.

The gate starts subscriber, inference, course receiver and sender before publishing 30 historical Paderborn records. It requires at least one acknowledged advisory while fewer than 30 inputs have arrived, verifies all 30 frozen-model results against the original archive, and expects 30 event, 30 decision, 30 advisory and 2 approval request receipts. It reruns inference and retransmits all messages to verify parity/deduplication, restarts the receiver, then exercises approve/reject using explicitly automated test decisions. One simulated execution must be acknowledged; a rejected one must not execute. Approval state is checked after reopening the database.

Success is course_prefix_passed, not full eight-source acceptance, human browser acceptance or instructor contract acceptance. A failed gate writes diagnostics; never rename a failed run to PASS. For a separate manual operator rehearsal, use a fresh run (do not reuse the already decided fixture tickets) and the course operator instructions. The runner stops its own workers; Mosquitto remains running.

Open gates: actual execution with original archive, separate manual dashboard/approval rehearsal, official classroom contract, timed demo and final exports/video.
