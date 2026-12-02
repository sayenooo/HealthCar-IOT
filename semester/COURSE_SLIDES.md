# Technical presentation outline — IoT + AI

This outline supports the [ten-slide technical overview](HealthCar_IOT_Final_Presentation.pptx). Use the [three-slide defense deck](defense/README.md) for the timed presentation.

| Slide | Title | Content / visual |
|---|---|---|
| 1 | HealthCar-IOT | IoT and Agentic AI-Based EV Health Monitoring and Predictive Maintenance |
| 2 | Why HealthCar? | From heterogeneous measurements to actionable inspection recommendations; research prototype |
| 3 | Data sources | Eight feeds; Battery, Motor, Inverter, Thermal, Charging; separate assets |
| 4 | AIoT architecture | Course architecture diagram: MQTT, inference, agent, action receiver and ACK |
| 5 | ML and held-out testing | Thermal 120 s MAE 0.602 vs 0.914 C; Charging AUC 0.804; Paderborn fusion F1 0.619 |
| 6 | False alarms and limitations | Charging TP 7548 / FP 7237 / FN 10306 / TN 130750; FPR 5.24%; recall 42.28% |
| 7 | Agentic AI tools | Current evidence, scoped history, prediction; deterministic decisions with evidence |
| 8 | Human approval | Advisory warning independent; approve/reject simulated ticket; MQTT ACK and audit |
| 9 | Live demonstration | Bounded Paderborn course prefix PASS: 30 matches, ACK before replay end; separate manual approval PASS; fresh presentation run still required |
| 10 | Validation and conclusion | 8/8 historical gates, 900033 inputs; fixture CI vs physical validation; remaining classroom integration and AI disclosure |

Use the [evaluation table](../iot/COURSE_EVALUATION.md) and original source reports for questions. Report live-course results with the scope and conditions of the corresponding verification.
