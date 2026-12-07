# HealthCar 3.0 — IoT + AI course submission

**Sejong University | EV health monitoring and predictive maintenance**

## Start here

| What to review | Material |
|---|---|
| Project and quick start | [Main README](../README.md) |
| Current website | [HealthCar 3.0 setup](../iot/HEALTHCAR_V3.md) |
| Actual historical MQTT + ML + agent demonstration | [Integrated demo guide (candidate)](../iot/DEFENSE_LIVE.md) |
| Three-minute recording and presentation | [Defense guide](defense/README.md) · [Three-minute narration](defense/DEMO_SCRIPT.md) |
| Technical report | [Markdown report](FINAL_REPORT.md) · [Earlier English DOCX (reference only)](HealthCar_IOT_Final_Report.docx) |
| Architecture | [Course workflow](COURSE_ARCHITECTURE.md) · [Original pipeline](../iot/SYSTEM_ARCHITECTURE.md) |
| Experimental results | [Held-out evaluation](../iot/COURSE_EVALUATION.md) |
| Acceptance evidence | [Full historical replay](../iot/FULL_ACCEPTANCE_2026-11-28.md) · [Bounded MQTT run](../iot/COURSE_ACCEPTANCE_2026-11-30.md) · [Manual review rehearsal](../iot/COURSE_MANUAL_2026-11-30.md) · [7 December integrated acceptance](../iot/DEFENSE_ACCEPTANCE_2026-12-07.md) |

## Instructor criteria and evidence

| Criterion | Demonstration |
|---|---|
| Real-world problem | Monitoring five EV component domains and supporting maintenance decisions |
| Dataset as sensor replica | Historical measurements replayed through actual MQTT in the research pipeline |
| Agentic AI | Contextual deterministic agent, evidence tools, action proposals and human approval for simulated high-risk tickets |
| Single UI | HealthCar 3.0 cockpit; the new candidate displays historical MQTT evidence and includes a local operator review page |

The default cockpit uses synthetic telemetry. The integrated demo uses an authorized Paderborn archive and a local broker; it is a separate historical laboratory workflow, not a physical vehicle. The student-reported 7 December integrated manual historical run matched all eight recorded-evidence checks; nine student-provided synthetic cockpit screenshots were reviewed visually, but do not show the historical runtime. The agent is deterministic, not an LLM.

## What has been verified

- The recorded 28 November historical run passed eight source gates and restart parity, processing 900,033 measurements and 934,836 results. These are coverage counts, not predictive accuracy.
- The recorded 30 November local course run passed a bounded 30-record historical prefix, including MQTT acknowledgements and automated approval checks. A separate manual operator rehearsal was documented.
- The student-reported 7 December native Windows manual run matched all eight recorded-evidence checks, including one executed approved ticket and one unexecuted rejected ticket. See [local acceptance evidence](../iot/DEFENSE_ACCEPTANCE_2026-12-07.md).
- Candidate CI checks run against fixtures and source integrity. See [Actions](https://github.com/sayenooo/HealthCar-IOT/actions) and the [candidate pull request](https://github.com/sayenooo/HealthCar-IOT/pull/3) for revision-specific results.

## Remaining submission items

- Run-specific screenshots were not collected; retain the student-supplied JSON as evidence and identify the recorded checkout revision as reported, not independently attested. No additional standalone screenshot capture is planned.
- Verify the official classroom broker contract if required by the instructor.
- Record and publish the requested three-minute real application demonstration; replace outdated presentation binaries with the final approved versions.
- Confirm student details, AI-use disclosure and final report export.

## Technical reference

[MQTT loop](../iot/COURSE_LOOP.md) · [Human approval](../iot/COURSE_APPROVAL.md) · [Integration contract](../iot/COURSE_CONTRACT.md) · [Course rubric](../iot/COURSE_RUBRIC.md) · [Defense Q&A](DEFENSE.md) · [Academic architecture SVG](HealthCar_Academic_Architecture.svg)

Legacy media and intermediate research evidence are retained for reproducibility, not presented as the current application.
