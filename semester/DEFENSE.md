# HealthCar-IOT — defense guide

## Opening (English)

Good afternoon. Today I will present HealthCar, an IoT-based electric vehicle health monitoring and predictive maintenance research system with contextual Agentic AI. The project integrates eight historical measurement feeds across five component domains into a unified advisory interface.

## Five-minute demonstration

Follow the [verified runbook](../iot/DEMO_RUNBOOK.md).

1. Explain the seven-layer architecture and virtual IoT sensors.
2. Show the overview: 900,033 input events, 934,836 model results, and 8/8 full source gates.
3. Open Battery / NASA B0018 / 1-cycle SOH forecast; explain observed versus forecast values.
4. Open Inverter / AI Agent; show warning, reassessment and signal lifecycle.
5. Show Motor, Thermal and Charging task outputs.
6. Run the bounded Paderborn MQTT demo, which passed the Windows rehearsal with 30 matching outputs and two notifications.
7. Show the evidence history and JSON export.

## Questions

**Why virtual sensors?** Historical measurements make it possible to exercise the real MQTT communication and inference path without physical hardware.

**What is agentic about the agent?** It observes, analyzes, decides, acts through advisory messages and reassesses incoming evidence using up to five compatible results. It is deterministic, not an LLM.

**What is your accuracy?** The 8/8 result is a software integration gate. Model-specific predictive performance is separate and some candidates did not outperform baselines.

**Does HealthCar predict vehicle failures?** Not validated on physical vehicles. The charging risk model estimates a reported technical termination-code event probability only.

**What happens when observations are missing?** The system explicitly abstains and requests observations; no healthy state is inferred.

**What is the contribution?** A reproducible integration of heterogeneous historical measurements, MQTT, eleven analytical tasks, a contextual advisory agent, evidence persistence and a unified dashboard.

## Before submission

Verify the diagram, report and presentation match the implemented scope. Confirm the required diagram generation tool with the instructor. Rehearse the full dashboard and fresh bounded demo. Keep the original completed acceptance folder intact.
