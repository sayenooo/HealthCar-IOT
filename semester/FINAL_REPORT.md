# HealthCar: IoT and Agentic AI-Based EV Health Monitoring and Predictive Maintenance

Final report — release candidate | IoT + AI semester project | 7 December 2026

## Abstract

HealthCar is a research prototype that combines historical virtual sensors, MQTT, source-specific predictive models and a contextual advisory agent. It covers eight historical feeds across battery, motor, inverter, thermal and charging domains. The original integration run processed 900,033 measurement events and produced 934,836 model results, with eight source gates and restart parity passed. Course extensions add callable evidence tools, risk-tagged action proposals, MQTT receiver acknowledgements and human approval for simulated maintenance tickets. Held-out evaluations reveal both useful predictive results and limitations. The system is not a validated vehicle fault diagnostic or physical controller.

## 1. Motivation and objective

Unexpected component abnormalities may increase inspection burden and disrupt operation. HealthCar investigates how IoT data communication, task-specific prediction and evidence-based recommendations can be integrated into one reproducible workflow. The objective is to demonstrate a safe advisory loop, not to claim that independent historical assets represent a single live EV.

## 2. Data and methods

| Domain | Source and task |
|---|---|
| Battery | BMW pack-voltage monitoring; NASA laboratory cell SOH forecasts at 1, 5 and 10 recorded cycles |
| Motor | Paderborn bearing condition classification (fusion runtime); PRONOSTIA future vibration indicator at 300 s |
| Inverter | NASA laboratory IGBT Vce monitoring and 60 s forecast |
| Thermal | TUM CUPRA Born coolant temperature monitoring and 30/60/120 s prediction |
| Charging | Controlled current-response monitoring/expectation; technical session termination within 30 min |

Historical measurements are replayed as virtual sensors. Original model artifacts and source archives are hash-pinned; data, model identities and causal input restrictions are preserved. Evaluation follows source-specific held-out asset, trip, condition-group or chronological splits. See [evaluation evidence](../iot/COURSE_EVALUATION.md) for exact protocols, comparators and limitations.

## 3. System design and implementation

1. Virtual sensor adapters publish measurement envelopes to MQTT.
2. Subscriber validates identifiers, sequence, topic and source clock and stores measurements.
3. Frozen model inference produces normalized task-specific results and availability flags.
4. Contextual agent examines up to five compatible observations, chooses an advisory and records its evidence and reason. Its deterministic tool adapter reads current health evidence, bounded history and predictions.
5. Course sender forwards committed inference as event, decision and action messages via MQTT. Low/medium advisory actions are stored by the receiver before application-level ACK; high-risk simulated ticket requests enter a pending approval state.
6. Local operator approves or rejects with a reason. Only approved simulated actions can be dispatched; receiver checks matching approval and commits execution receipt atomically. Repeated delivery is idempotent.
7. The original Streamlit research dashboard and operator console display evidence and approval state. HealthCar 3.0 adds a unified browser cockpit, with a separate historical research panel. The defense candidate projects actual bounded-course SQLite inference and MQTT receiver evidence into that panel and adds a local manual review page using the existing approval and dispatch functions. The default vehicle overview uses separate synthetic scenarios.

See [original architecture](../iot/SYSTEM_ARCHITECTURE.md) and [course extension architecture](COURSE_ARCHITECTURE.md). The sidecar can run alongside inference; a simultaneous 30-record archive-backed Paderborn course run passed on 30 November.

## 4. Evaluation and results

Historical acceptance on 28 November: 900,033 input events, 934,836 results, 738,838 reference matches at absolute tolerance 1e-9, 15,328 model notification flags, 8/8 restart parity. These numbers measure coverage and numerical reproduction, not detection accuracy.

| Selected experiment | Held-out outcome | Interpretation |
|---|---|---|
| BMW voltage | 1.420 V MAE vs electrical Ridge 1.143 V | Comparator better |
| NASA +1 cycle | 0.469 pp vs persistence 0.566 pp | Lower error; equal to drift |
| Paderborn fusion | Macro F1 0.619; damage recall 51.66% | Laboratory bearing condition only |
| PRONOSTIA | log1p RMS MAE 0.04732 vs 0.04069 | Baseline better |
| IGBT current Vce | 0.1240 V vs 0.1265 V | Small gain; future task selects persistence |
| Thermal +120 s | 0.602 vs 0.914 C | 34.1% lower MAE |
| Charging +30 min | Brier 0.08010 vs 0.09096; ROC-AUC 0.804 | Known stations, future period, code target |

Charging warning counts on 155,841 test sessions: TP 7,548; FP 7,237; FN 10,306; TN 130,750. Precision 51.05%, recall 42.28%, FPR 5.24%, false discovery rate 48.95%. Paderborn fusion weighted classification FPR is 26.98%, not notification FPR. Without verified failure labels, warning counts cannot be treated as false alarms. See the [metric reproduction](../iot/course_metrics.py).

## 5. Safety and agent quality

The agent is deterministic, not an LLM. It retains task scope, logs evidence and abstains on unavailable data. The approval system governs a simulated inspection-ticket workflow only; informational warnings do not wait for approval. No vehicle control, automatic repair, real ticket submission or physical failure probability is supported. The local operator name is an audit label, not authenticated identity.

The course interface defines versioned message/ACK schemas and a configurable namespace. External broker settings fail closed unless explicit opt-in, TLS, credentials and a dedicated namespace are provided. Classroom ACLs and the instructor's exact contract must still be confirmed.

## 6. Reproducibility and validation

The [original runbook](../iot/DEMO_RUNBOOK.md) reproduces the 30-record Paderborn baseline with the authorized Motor archive. Course CI includes unit, schema, fixture-based broker, duplicate-delivery and approval tests. The 30 November simultaneous archive-backed Paderborn course prefix passed in 46.188 seconds, with 30 matching results, 30 advisory actions, two approval requests, an ACK before replay ended, inference restart and delivery retry parity, and automated approval safety. See [run evidence](../iot/COURSE_ACCEPTANCE_2026-11-30.md). A separate fresh 30-record manual rehearsal prepared two pending requests. The operator browser showed one approved acknowledged simulated ticket, one rejected unexecuted ticket, zero pending requests, and zero additional executions on the final dispatch. See [manual browser evidence](../iot/COURSE_MANUAL_2026-11-30.md). Classroom acceptance remains open. Original source archives and private local logs are not redistributed.

### HealthCar 3.0 candidate verification (7 December)

At candidate revision `8c82be55ef07456115d71987e1576dbe7791c3c5`, the IoT, research integrity and Chromium browser workflows passed. The browser suite completed 10/10 tests, including review persistence, unauthorized requests, navigation, mobile layout and screenshot capture. See [browser evidence](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47779455759) and [IoT CI](https://github.com/sayenooo/HealthCar-IOT/actions/runs/47779455773). The browser review uses a constructed fixture; it is not a new archive-backed MQTT acceptance. On 7 December the student reported a new archive-backed integrated manual Windows run using native Mosquitto, not Docker. All eight recorded-evidence checks matched: 30 measurements, 30 results, two notifications, 30 event/decision/action receipts, two approval requests and one executed approved action; the rejected action remained unexecuted. See [local acceptance evidence](../iot/DEFENSE_ACCEPTANCE_2026-12-07.md). This is student-reported evidence, with final run-specific visual capture still outstanding. See the [integrated demo runbook](../iot/DEFENSE_LIVE.md).

## 7. Limitations and future work

Separate physical assets, small cohorts, historical rather than prospective tests, absent confirmed physical fault labels, known charging stations and incomplete field validation limit generalization. Some predictive methods underperform baselines. A dedicated official classroom integration test and new field data are needed. No real-time physical sensor acquisition or production security claim is made.

## 8. AI-use disclosure draft

ChatGPT assisted with architecture discussion, software development, test design, debugging, documentation and presentation preparation. The student should verify and amend this statement to accurately describe all tools used, personal contributions and actual execution. The deterministic deployed policy does not call ChatGPT. The student must be able to explain source splits, model metrics, MQTT flow and safety behavior independently.

## References and submission evidence

- [Original source/component references](../components/README.md)
- [Full historical acceptance](../iot/FULL_ACCEPTANCE_2026-11-28.md)
- [Evaluation report and underlying protocols](../iot/COURSE_EVALUATION.md)
- [MQTT transport](../iot/COURSE_LOOP.md), [approval](../iot/COURSE_APPROVAL.md), [contract](../iot/COURSE_CONTRACT.md)
- [Course rubric and outstanding gates](../iot/COURSE_RUBRIC.md)

Before submission: fill private student/course fields, verify classroom acceptance, check required file format, export final report, rehearse and record video. This release candidate must not be presented as a fully accepted classroom deployment. The existing DOCX export predates this Markdown revision and should be replaced before submission.
