# Semester project release candidate — HealthCar-IOT

Version label proposed: v1.0.0-iot-research. This document describes a research software milestone, not production vehicle readiness.

- Full Windows historical integration passed on 6f15093 (8/8 source gates).
- Dashboard v3 passed CI on 0eef69b and representative Windows browser checks, including telemetry, agent history and JSON export.
- Fresh Paderborn demo on 762c951 passed with 30 inputs, 30 reference-matching outputs and two notification flags; restart parity true.
- Original research archives and original physical-EV acceptance boundaries remain unchanged.

See [full acceptance](FULL_ACCEPTANCE_2026-11-28.md), [architecture](SYSTEM_ARCHITECTURE.md), [dashboard evidence](DASHBOARD_V3.md), [setup](README.md), and [demonstration](DEMO_RUNBOOK.md).

The local acceptance databases, original ZIPs and generated logs are not packaged in Git. The report, slides and academic architecture are separate submission materials; no claim is made that Gemini generated the diagram. A complete repository release requires final CI and review of the existing pull request. No independent vehicle failure validation or production security certification is implied.
