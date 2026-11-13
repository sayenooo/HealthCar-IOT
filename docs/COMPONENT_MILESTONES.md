# HealthCar — research milestones and validation gates

**Status reviewed 13 November 2026. Next engineering milestone: source-aware research prototype; independent Battery EV validation remains open.**

[v11 feature augmentation](../components/battery/ev_validation/reports/experiments/20261105_feature_augmentation_v11/REPORT.md), its selection/error audit and the brand2 full-history comparison are complete. Primary v11 selection passes brand1 only. The [complete offline verification](../reports/full_component_check_20261113/README.md) passed all twelve steps; the recorded root suite passed 500 tests and the shared adapter checked 776,301 saved records.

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
- **Battery active:** all **347 NC2023 EVs** are disclosed development data. Primary v11 Recall/FPR: brand1 **70.00%/7.74%**, brand2 **56.25%/6.06%**, brand3 **66.67%/7.69%**. Only brand1 passes the primary gates; do not select per-profile winners from outer results. The fixed brand2 full-history comparison detected **9/16** anomalies versus **11/16** with the cleaned reservoir, with **2/33** false alerts in both arms; all five shared misses persisted. The sampling hypothesis is closed. DTI remains unscored pending input-contract and independence evidence.
- **Battery capacity:** separate INL reference-capacity **PASS_SCOPED**, four VINs, MAE **2.304 Ah** vs persistence **4.200 Ah**. Tested horizons **216–406 days**. This is not live SOH or a failure-date predictor.
- **Motor:** 12 Paderborn bearings, 952 examples, held-out macro F1 **0.748 / 0.631 / 0.619** for vibration/current/fusion. Six PRONOSTIA bearings, +300 s log1p(RMS) MAE **0.04732** vs better simple baseline **0.04069**; nominal 90% interval coverage **81.8%**. Retain this negative comparison.
- **Inverter:** four laboratory IGBT devices. A MAE **0.1240 V** vs **0.1265 V**, about **1.9%**, below the 5% improvement criterion; interval coverage **80.9%**. B selected persistence in every fold, MAE **0.1234 V**. This is device-level evidence.
- **Thermal:** four CUPRA Born. The 10 s task improves MAE **2.1%**, below 5%; 30/60/120 s tasks improve **17.2% / 25.9% / 34.1%**. No verified cooling-fault labels; pump/fan and other input gaps remain.
- **Charging:** A MAE **0.1083 A** vs **0.1100 A**, **1.54%**, below 5%. B Brier **0.08010** vs **0.09096**, **11.94%** improvement, on **155,841** future sessions. Warning precision/recall **51.1%/42.3%**. All **92** test stations occurred in training; physical EV identity is unavailable.

All five components now have their execution code in the repository. Inverter, Thermal and Charging imports preserve original file hashes; the common offline runner hydrates their pinned source/model packages into isolated working directories. Large data/models remain external. This is executable research verification, not full-vehicle integration. See [runner instructions](COMPONENT_RUNNER.md) and component READMEs for source boundaries.

## Research prototype and acceptance

The research prototype can proceed while scientific acceptance gates remain open. All five components have source-bound runtime integrations; Battery lab SOH and NC2023 validation retain separate workflows. A common verification launcher is complete, but scenario orchestration, a unified research demonstration and whole-chain robustness evidence remain open. See the [G5/G6 implementation checklist](../plans/RESEARCH_PROTOTYPE_G5_G6.md).

The following are distinct workstreams, not a requirement to wait for independent EV acceptance before building a research replay:


1. Define each physical asset, target, horizon, provenance and ten A/B task cards.
2. Freeze independent groups, baseline, calibration and success criteria before evaluation.
3. Report positive and negative results within the measured domain.
4. Validate each claimed capability on compatible independent EV assets.
5. Integrate the shared contract and sequential replay without combining unrelated assets into a fictitious vehicle.
6. Evaluate live operation, missing data, uncertainty and owner-facing decisions on a genuine EV.

**Current decision:** Battery validation remains **ACTIVE**. Full component acceptance and final system integration remain open. [Next actions](../plans/NEXT_RESEARCH_GATES.md) separate the next engineering deliverable from scientific data requirements.

