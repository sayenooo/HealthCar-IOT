# G5/G6 research prototype — implementation checklist

Reviewed 13 November 2026 against main checkpoint `c639b5b529330fab3e8359bbe20ea2bcb123bf04`.

## Established baseline

The [full verification](../reports/full_component_check_20261113/README.md) completed all twelve offline checks, with 500 root tests and 776,301 saved records checked by the interface/adapter. Five components have source-bound runtime integrations. This evidence does not complete a unified user-facing prototype or independent EV acceptance.

## Next bounded deliverable: G5 replay orchestration

Status: **in progress**. The first [saved-result playback increment](../docs/RESEARCH_REPLAY.md) provides a source manifest, checked playback and a readable report across all five components. It does not yet route raw/source inputs through models; full G5 acceptance remains open.

1. Inspect the existing runner, component runtime APIs and result adapter; reuse their validation and source boundaries.
2. Define a versioned scenario manifest listing source/package identity, physical asset, clock domain, task, input path and model reference. Separate replay order from source time. Reject incompatible sources and ambiguous identity.
3. Add one command that routes each supported source input to its component runtime and writes normalized results plus a run manifest. State belongs to its source asset/session; independent laboratory and EV sources never become one synthetic vehicle.
4. Preserve task-specific availability, uncertainty, horizons and notification semantics. Missing required inputs must not imply healthy status. Do not add a cross-component health score or physical failure probability.
5. Produce a readable research report grouped by source and task: observation or forecast, time/horizon, evidence scope, unavailable reason and notification explanation. Label saved-result playback separately from new runtime inference.
6. Explicitly enumerate unsupported paths. Battery laboratory SOH and NC2023 research workflows must not silently appear as live pack inference.

G5 acceptance: a documented, repeatable command runs the supported scenarios across all five components, produces validated output and a readable report, and preserves traceable input/model provenance. Record exact supported tasks; do not mark all ten capabilities as EV validated.

## Following deliverable: G6 system verification

Status: **planned**, not completed by the twelve-step component verification.

- Test the complete orchestration path for missing/invalid inputs, duplicate and out-of-order records, delayed observations, model errors and repeated runs.
- Check source-state isolation, declared clock handling, unavailable propagation, deterministic results and failure recovery. Preserve component-specific causal availability rules.
- Measure processing time and report workload/hardware; do not infer live vehicle latency from offline batch throughput.
- Demonstrate normal available results, unavailable states and research notifications, with input provenance and explanations.
- Publish the command, scenario manifest, test results, limitations and a reproducible demo report. Keep engineering completion separate from scientific acceptance.

G6 acceptance: the supported common scenario path passes the declared robustness checks and has reproducible evidence; residual gaps remain listed explicitly.

## Independent research workstream

Battery needs dated fault/service outcomes with aligned telemetry, comparable normal controls and an independent compatible physical-EV cohort. All 347 NC2023 EVs remain development data. Brand2 full-history sampling did not solve recall; do not reopen that experiment without new evidence. DTI remains unscored until its input contract and independence are established.

Other components retain their documented transfer, labels and calibration gaps in the [capability registry](capability_registry.csv). No model, threshold or scientific acceptance flag changes with this plan.
