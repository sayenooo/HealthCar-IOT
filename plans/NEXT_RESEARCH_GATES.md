# Next research gates

**5 November 2026 — current work: Battery EV Validation.**

The [brand2 full-history comparison](../components/battery/ev_validation/reports/experiments/20261105_brand2_full_history/REPORT.md) is complete. The fixed ExtraTrees model detected 11/16 anomalies with the cleaned reservoir and 9/16 with all clean fragments, at 2/33 false alerts in both arms. All five shared misses persisted. Close this sampling experiment and prioritize dated fault/service evidence with aligned telemetry and comparable controls. Full battery acceptance remains open.

**Previous v11 audit:** [v11 error and selection audit is complete](../components/battery/ev_validation/reports/experiments/20261105_v11_error_audit/REPORT.md). Five brand2 anomalies are missed by all six v11 candidates; their descriptive union reaches only 11/16, below the required 12/16. Brand3's union exceeds the FPR limit. All 60 inner policy choices were reproduced, and calibration influence was measured without changing thresholds. The subsequent full-history study above addressed the sampling hypothesis. No v12 is executed and no independent validation is claimed.

[v11 feature augmentation results](../components/battery/ev_validation/reports/experiments/20261105_feature_augmentation_v11/REPORT.md) remain unchanged. Primary policy meets gates only for brand1; the combined representation meets brand1/brand3 gates but fails brand2. No per-profile outer winner selection; independent physical-EV validation remains required.

Previous v10 checkpoint:

The conditional-response v10 experiment below is now executed: [results](../components/battery/ev_validation/reports/experiments/20261104_conditional_v10/REPORT.md). No variant passes all three profiles. Next, compare v10/v9 misses in brand2/brand3, establish a supported error hypothesis, and freeze any new experiment before evaluation. Do not choose per-profile winners using these outer results. Compatible independent physical-EV evidence is still required.

Initial selected A/B studies have been executed for all five components. Follow the [current milestones](../docs/COMPONENT_MILESTONES.md), not the historical progress wording in the v2.0 planning PDFs.

## Executed v10 experiment — retained protocol rationale

1. Read the [29 October checkpoint](../components/battery/ev_validation/GITHUB_CHECKPOINT.md), current state, failed transfer and 19-miss error analysis.
2. Freeze the [conditional response draft](../components/battery/ev_validation/docs/NEXT_CONDITIONAL_RESPONSE_EXPERIMENT_DRAFT.md) before execution: voltage/temperature residual target, input contract, operating-condition controls, model/baseline, aggregation, splits and acceptance criteria.
3. Predefine the comparison of 256-fragment sampling against complete clean histories, and q90 aggregation against a tail/residual statistic. The audit found six persistent misses affected by q90 aggregation, two outside the sample and eleven unexplained by those rules; analogous flags also occur in 33 normal EVs. These findings motivate an experiment, not a new detection claim.
4. Keep whole-EV splits and fit-only normalization/reference estimation. Do not tune on held-out outcomes or relabel disclosed NC2023 vehicles as a fresh external test.
5. Evaluate each claimed profile against the original gates: ROC-AUC ≥0.75, Recall ≥0.70, FPR ≤0.10 and AP above prevalence. Preserve negative results and compare false-alert burden as well as recall.
6. If development passes, freeze the complete input/model/threshold procedure, then obtain a compatible independent physical-EV cohort for external evaluation. New fragments from known EVs do not satisfy this gate.

The 1 November cleanup did not train models. The separate 4 November v10 experiment fitted and evaluated constant and Ridge normal-response models.

## DTI — blocked input contract

The retained schema check concerns EV 0 tensors, not model performance. Before scoring, establish channel meanings/units, scaler provenance and inversion, time/sampling semantics, label timing and physical-vehicle independence from previous sources. The source is described as 80 EVs with only three anomalous cases; this limits the strength of any eventual evaluation. Use the [required clarifications](../components/battery/ev_validation/docs/DTI_REQUIRED_CLARIFICATIONS_2026-10-29.md). No request has been sent.

## Preserve separate evidence

- INL reference-capacity remains **PASS_SCOPED** on four VINs and tested 216–406 day horizons. Do not turn it into live SOH, road failure risk or a universal maintenance date.
- BMW road voltage, NASA/CALCE cells and NC2023 anomaly work retain separate physical identities and targets.
- Motor: retain negative forecast comparison; obtain EV traction-motor data, documented faults and calibrated prospective warnings.
- Inverter: distinguish four laboratory IGBT devices from a complete inverter; obtain field inputs and outcomes.
- Thermal: retain successful temperature horizons and the failed 10 s improvement gate; acquire cooling-actuator channels and true fault labels.
- Charging: retain time-ordered results; assess unseen stations and known EV identities, and distinguish termination codes from diagnosed defects.

## Repository and integration work

- **Completed 12 November:** [Cross-Python G5 checkpoint](../reports/g5_cross_python_replay_20261112/README.md) confirms the 12-step offline runner PASS on both Python 3.12.16 and 3.13.5, with exact matching SHA-256 for all five normalized runtime streams. This closes the interpreter-specific reproducibility check, not independent EV validation.
- **Completed 12 November:** [twelve-step offline launcher PASS](../reports/g5_full_replay_20261112/README.md) across all five pinned research archives, with separately generated source-aware bounded demo and digest-bound output verification. Execution used Python 3.13.5; the recommended Python 3.11/3.12 run and real single-EV validation remain open. This does not alter any research acceptance decision.
- Completed 6 November: Inverter, Thermal and Charging execution scripts/protocols/source metadata imported with per-file provenance; [common offline runner](../docs/COMPONENT_RUNNER.md) verifies all five components against pinned external archives. Large data/models remain outside Git.
- Completed 7 November: [task-aware result API](../docs/COMPONENT_RESULT_API.md) separates current observations from forecasts and provides explicit unavailable results. The common offline runner includes its semantic checks.
- Completed 7 November: [Battery voltage runtime](../docs/BATTERY_RUNTIME.md) connects the frozen BMW monitoring model directly to the result contract, with required-input checks and trip-isolated history.
- Completed 7 November: [Motor runtimes](../docs/MOTOR_RUNTIME.md) connect frozen laboratory bearing classification and 300-second vibration forecasting to the common result API, with source-bound state and full saved-reference replay. This is an engineering integration, not road-EV Motor acceptance.
- Completed 11 November: [Inverter runtime](../docs/INVERTER_RUNTIME.md) connects frozen conditional Vce monitoring and 60-second forecasting to the common result API. All archived capture results are reproduced; each source session owns its history and failed inference rolls back both tasks.
- Completed 12 November: [Thermal runtime](../docs/THERMAL_RUNTIME.md) connects delayed temperature monitoring and 30/60/120-second forecasts to the common result API. History is isolated by recording segment; all archived available results and feature-quality states are verified separately.
- Completed 12 November: [Charging runtimes](../docs/CHARGING_RUNTIME.md) connect signed-current expectation/monitoring and technical session termination-code risk to the shared result API. Source identity, strict outcome/report availability and an explicit history-completeness assertion protect the separate histories.
- Next engineering work: build source-aware orchestration and a research demo using these runtime results, preserving separate physical assets, clocks and unavailable states. Battery lab SOH and NC2023 validation remain separate; final vehicle integration is still open.
- Keep the ten-task [capability registry](capability_registry.csv) current.
- After component acceptance, test the common result contract, causal sequential replay, missing inputs and owner explanations on one genuine vehicle.

A completed research experiment does not automatically set `ev_component_validated` or `fully_integrated` to true.


