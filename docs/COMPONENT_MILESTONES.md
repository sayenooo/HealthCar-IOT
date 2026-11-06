# HealthCar — research milestones and validation gates

**Status reviewed 4 November 2026. Active work: Battery EV Validation.**

[Conditional response v10](../components/battery/ev_validation/reports/experiments/20261104_conditional_v10/REPORT.md) is executed: eight fixed variants on 347 disclosed EVs, 177 verification checks. Ridge/full/q90 meets numeric development gates on brand1 only; no variant passes all profiles. v9 metrics below are preserved historical reference.

Experiment execution, useful improvement over a baseline, EV-component acceptance and system integration are separate decisions. Initial selected A/B studies exist for all five components. None establishes a complete EV-wide system.

| Component | A — Monitoring | B — Predictive maintenance | Open acceptance |
|---|---|---|---|
| [Battery](../components/battery/README.md) | Initial BMW i3 voltage study; current NC2023 anomaly development | NASA/CALCE lab SOH; separate INL EV reference-capacity study | Current anomaly recall fails; fresh compatible physical EVs needed |
| [Motor](../components/motor/README.md) | Paderborn laboratory bearing classification | PRONOSTIA +300 s vibration indicator | EV traction-motor transfer; forecast improvement and calibration |
| [Inverter](../components/inverter/README.md) | Vce expected behavior on four laboratory IGBT devices | Future Vce on the same source domain | Whole EV inverter data; useful improvement and field outcomes |
| [Thermal](../components/thermal/README.md) | Temperature behavior on four CUPRA Born | Future temperatures at 30/60/120 s | Cooling fault labels, missing channels and broader EV validation |
| [Charging](../components/charging/README.md) | Controlled charging-current response | Future technical termination code within 30 min | Independent unseen stations/EVs; code is not component diagnosis |

## Evidence retained

- **Battery initial:** eight road trips, 547 scored ten-second windows. Selected voltage MAE **1.420 V** vs electrical Ridge **1.143 V**. NASA/CALCE cells are separate physical assets; their SOH is not BMW pack SOH.
- **Battery active:** all **347 NC2023 EVs** are disclosed development data. v9 Recall/FPR: brand1 **56.67%/6.55%**, brand2 **50.00%/3.03%**, brand3 **55.56%/8.79%**. Recall remains below 70% in every profile. Retain the failed frozen brand1 → brand3 transfer and the 19-miss error analysis. DTI has no scores; the input contract and independence are unresolved.
- **Battery capacity:** separate INL reference-capacity **PASS_SCOPED**, four VINs, MAE **2.304 Ah** vs persistence **4.200 Ah**. Tested horizons **216–406 days**. This is not live SOH or a failure-date predictor.
- **Motor:** 12 Paderborn bearings, 952 examples, held-out macro F1 **0.748 / 0.631 / 0.619** for vibration/current/fusion. Six PRONOSTIA bearings, +300 s log1p(RMS) MAE **0.04732** vs better simple baseline **0.04069**; nominal 90% interval coverage **81.8%**. Retain this negative comparison.
- **Inverter:** four laboratory IGBT devices. A MAE **0.1240 V** vs **0.1265 V**, about **1.9%**, below the 5% improvement criterion; interval coverage **80.9%**. B selected persistence in every fold, MAE **0.1234 V**. This is device-level evidence.
- **Thermal:** four CUPRA Born. The 10 s task improves MAE **2.1%**, below 5%; 30/60/120 s tasks improve **17.2% / 25.9% / 34.1%**. No verified cooling-fault labels; pump/fan and other input gaps remain.
- **Charging:** A MAE **0.1083 A** vs **0.1100 A**, **1.54%**, below 5%. B Brier **0.08010** vs **0.09096**, **11.94%** improvement, on **155,841** future sessions. Warning precision/recall **51.1%/42.3%**. All **92** test stations occurred in training; physical EV identity is unavailable.

All five components now have their execution code in the repository. Inverter, Thermal and Charging imports preserve original file hashes; the common offline runner hydrates their pinned source/model packages into isolated working directories. Large data/models remain external. This is executable research verification, not full-vehicle integration. See [runner instructions](COMPONENT_RUNNER.md) and component READMEs for source boundaries.

## Acceptance sequence

1. Define each physical asset, target, horizon, provenance and ten A/B task cards.
2. Freeze independent groups, baseline, calibration and success criteria before evaluation.
3. Report positive and negative results within the measured domain.
4. Validate each claimed capability on compatible independent EV assets.
5. Integrate the shared contract and sequential replay without combining unrelated assets into a fictitious vehicle.
6. Evaluate live operation, missing data, uncertainty and owner-facing decisions on a genuine EV.

**Current decision:** Battery validation remains **ACTIVE**. Full component acceptance and final system integration remain open. [Next actions](../plans/NEXT_RESEARCH_GATES.md) define the next bounded experiment.

