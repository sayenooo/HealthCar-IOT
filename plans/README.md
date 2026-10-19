# HealthCar project plans (v2.0, 19 October 2026)

The [Master Project Plan](00_master_plan.pdf) defines the **global** research question, permanent two-module architecture, the cross-component G1–G6 implementation stages and scientific acceptance criteria. Each PDF below defines **one component's** two A/B research subproblems, inputs, evaluation and integration contract.

| Component | Plan | Status |
|---|---|---|
| Battery | [01 Battery](01_battery_subplan.pdf) | Selected research scope **complete**; see [evidence](../components/battery/README.md) |
| Motor | [02 Motor](02_motor_subplan.pdf) | Plan only — dataset audit / implementation pending |
| Inverter | [03 Inverter](03_inverter_subplan.pdf) | Plan only — dataset audit / implementation pending |
| Thermal management | [04 Thermal](04_thermal_subplan.pdf) | Plan only — dataset audit / implementation pending |
| Charging system | [05 Charging](05_charging_subplan.pdf) | Plan only — dataset audit / implementation pending |

**Global structure:** `Master Plan → 5 component subplans → 10 A/B task cards → experiments → shared result schema → sequential CSV replay → future EV-connected validation`.

The first component research results do not imply the full system works. Full live EV integration is future work. For each new component, add a versioned package under `components/<component>/` with a reproducible entry point, protocols, evidence, limitations, and a separate completed status.

## Current milestone (19 October 2026)

**Battery and Motor have completed their initial, evidence-bounded research milestones** (selected A/B subproblems and C1–C6); neither has been validated as a complete EV component, and the remaining three components are planned. See [Capability Registry](capability_registry.csv) and [Research Milestones](../docs/COMPONENT_MILESTONES.md). The Motor study is [here](../components/motor/README.md).
