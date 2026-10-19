# Next research gates — Battery, Motor, then all HealthCar components

This backlog preserves the full [Master Plan](00_master_plan.pdf) and five component subplans. Complete research experiments stay frozen; each new task is a separate independently evaluated iteration.

## Battery: open validation
- [ ] Audit matching real-EV BMS telemetry and independent EV/pack identities; separate road voltage monitoring from lab SOH.
- [ ] Test pack-specific monitoring on held-out vehicles/operating regimes; quantify review-alert burden and verify any fault labels.
- [ ] Obtain longitudinal pack degradation measurements and a defensible SOH target for the **same physical pack**.
- [ ] Only then model documented battery service events / time to intervention (if labels exist); evaluate prospective precision and calibrated risk.
- [ ] Test online CSV replay of a single EV without filling missing data from unrelated lab cells.

## Motor: open validation
- [x] Complete initial Paderborn laboratory bearing Monitoring experiment and independent held-out test.
- [x] Complete PRONOSTIA +300s vibration-indicator forecasting experiment, **including the negative ML-vs-baseline comparison**.
- [ ] Audit real traction-motor sensor availability, speed/load operating regimes and physical motor identity.
- [ ] Evaluate whether bench-bearing features transfer; collect independent field-motor test assets and documented faults.
- [ ] Find longitudinal damage progression and define an actual event/RUL target rather than calling vibration RMS a failure probability.
- [ ] Improve calibration and evaluate warnings prospectively with realistic false-alert and lead-time metrics.
- [ ] Validate common output/owner messaging for a genuine EV motor in system G5/G6.

## Remaining components
- [ ] Inverter: planned A/B studies on electrical/thermal context and component degradation; bench IGBT research must not be advertised as whole-EV inverter validation.
- [ ] Thermal: planned expected-temperature Monitoring and validated future threshold/condition tasks.
- [ ] Charging: planned behavior/interruption Monitoring and labeled future interruption/degradation targets.
- [ ] Each planned component follows task card → dataset audit → baseline → independent test → validated domain → replay integration.

**Rule:** A component may be tagged `research_milestone_executed` only for the stated targets and held-out source domain; `ev_component_validated` and `fully_integrated` remain false until their independent gates pass.
