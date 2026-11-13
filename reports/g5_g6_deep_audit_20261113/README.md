# HealthCar — evidence-first G5/G6 deep audit (13 Nov 2026)

**Scope:** code and written-evidence audit against the October 19 Master Plan, current G5/G6 checklist and the five source-separated component runtime contracts. This report does not claim new original-ZIP execution, model fitting, scientific verification, or field EV outcomes.

## Executive assessment

The project contains five source-bound research components and an explicit common normalized-result contract. Its twelve-step source-verification runner, five-stream integrity inventory, offline scenario, comparison script and optional process-tree memory profiler have been implemented or are under review in draft PR #14. The last CI run confirmed *before this audit's added changes* was GitHub Actions 43369006419 for head 88f5120, 3/3 success. It exercised mocked/synthetic integration, not the five original archive/model packages.

**G5 full integration = OPEN:** no generic new-source measurements -> verified source-specific preprocessing -> trusted frozen model -> independent session-state -> normalized result orchestration across all five components. The current one-command executable replays and verifies pinned original package inputs. A source-input router is still needed.

**G6 engineering acceptance = OPEN:** no fresh two-run original-package replay comparison, complete failure recovery on real models, independently measured throughput or real hardware memory profile. CI/fixture exercises do not close these.

**EV scientific validation = SEPARATE AND OPEN:** distinct lab devices, cells, test rigs, trips, temperature records, posts and retrospective labels are not observations of the same physical electric vehicle. No whole-EV fault probability, RUL or maintenance diagnosis is established.

## Evidence by original A/B research card

| Component | A / monitoring evidence | B / predictive evidence | Scope and caveat |
| --- | --- | --- | --- |
| Battery | BMW 8-trip voltage model. Selected result MAE 1.420 V; an electrical Ridge comparator is 1.143 V. Research flags are not faults. | NASA/CALCE cell SOH forecast; separate INL four-VIN reference-capacity result MAE 2.304 Ah vs persistence 4.200 Ah, scope-limited. | NC2023 347 EVs are development cohort; primary external anomaly gates pass brand1 only; independent fault/control validation still open. |
| Motor | Paderborn 12 bearings: vibration macro F1 0.748, currents 0.631, fusion 0.619. The runtime currently requires the frozen fusion feature branch. | PRONOSTIA +300 s vibration indicator MAE 0.04732, worse than baseline 0.04069; 90% interval coverage 81.8%. | Both are lab bearings, not EV traction motor, RUL or physical failure outcomes. **Review why fusion is the constrained runtime branch, without reselecting using a test set.** |
| Inverter | Four accelerated laboratory IGBTs, current Vce MAE 0.1240 vs 0.1265 V; 1.9% improvement below 5% gate, interval coverage 80.9%. | Future Vce 60s selected persistence in all folds, MAE 0.1234 V. | Pre-audited completed-capture features only; not EV inverter field diagnosis. |
| Thermal | Four TUM CUPRA Born temperature records: 10s MAE 0.286 vs 0.292 degC; 2.1% below 5% improvement gate. | 30/60/120s MAE improvements 17.2%, 25.9%, 34.1%. | No confirmed cooling-fault labels, pump/fan controls or validated overheating threshold. |
| Charging | Controlled-source signed current MAE 0.1083 vs 0.1100 A, 1.54% below 5% improvement gate. | Current expectation +0.1s; *separate* reported technical termination-coded session risk within 30min, Brier 0.08010 vs 0.09096 on 155,841 held-out sessions from stations already represented in training. | Not an independent EV fault probability. Technical session reporting time is assumed equal to session end for archival replay; unseen charging posts still unvalidated. |

The Master Plan has **ten A/B cards**, but the software task dictionary exposes **eleven source-specific task IDs**, because Charging current monitoring, current expectation and technical session risk are separate calls. Neither number equals scientific acceptance.

## Current actual architecture

Original approved source ZIPs (five independent packages) -> content SHA-256 preflight -> original twelve-step source-specific verifier -> five emitted normalized runtime JSONL -> original-runner SHA-256/bytes/records attestation -> source- and task-aware inventory -> research-only report. The optional two-run comparator compares original code/source/Python provenance and five output streams. The RAM profiler monitors the child execution using sampling, not OS exact peak measurement.

The five physical contexts are not exchangeable:
- Battery BMW completed **10-second**, 100-sample means, one known trip / frozen bundle; lab-cell SOH is a separate research task and not part of this runtime.
- Motor Paderborn completed **4-second** feature records with second-resolution source clocks and unique source members; PRONOSTIA is a different laboratory bearing cohort and clock.
- Inverter NASA IGBT pre-audited capture features, fixed device/session/fold and capture-relative time. No generic waveform-to-feature adapter.
- Thermal CUPRA source-local **10-second** snapshots and explicit age/causal availability; recording segments are not confirmed trips.
- Charging controlled **100-ms** current recordings versus a separate **per-charging-post** completed-session history, with report latency and explicit completeness watermarks. No physical vehicle identity across those tasks.

Critical design rule: the same field name, clock value or asset_id text from different sources is not sufficient to merge states. Source registry, physical asset type, supported task, units, schema, calibrated frozen artifact, complete source history and original time basis must all match.

## G5 open engineering work (priority order)

1. **P0: Real five-package verification** — stage all five approved exact SHA-256 ZIPs on an isolated machine; run the fixed G5 scenario in a new directory; record Python/package versions, code SHA, hardware, logs, original 12/12 statuses and runtime-file bindings. Keep all raw files and vehicle/source IDs private. Do NOT merge PR #14 because its mocked CI passes.
2. **P0: First genuinely new-input adapter** — specify one narrow source type first, rather than a fake universal EV interface. Accept only one approved original-domain task and trusted frozen model, with a versioned request manifest (package/model hash, source session, asset type, units/clock, input file SHA, validation policy). Reject unseen physical devices until transfer evidence exists. Never silently feed raw telemetry into a completed-feature model.
3. **P0: Source-aware routing** — route by exact approved task + source family + physical asset + session + frozen model/fold, instantiate independent state for each source, keep source clocks distinct, emit the existing component_result.v1 output. No task/model autodiscovery from arbitrary user paths or executable code. Disallow caller-provided prediction, future label, threshold, or derived-feature shortcut without provenance.
4. **P1: Demo contracts** — one available example, one unavailable (missing input), one bounded research-only notification with model/evidence/clock/units, and one explicitly unsupported (e.g. live laboratory SOH on a passenger EV); do not synthesize real-fault labels to fill gaps.
5. **P1: Honest acceptance matrix** — for every A/B card distinguish executed model research, baseline-relative improvement, supported runtime inference, real-source verification, and independent EV-domain scientific validation. Never use a single boolean 'fully integrated' without its evidence scope.

## G6 open engineering work

1. **P0 robustness:** corrupt ZIP and checkpoint, failed child process, timeout, incomplete G5 summary, partial JSONL, deterministic fail-closed result; run again only in a *new* directory. Mock tests are only the first layer.
2. **P0 temporal correctness:** missing, duplicate, reversed or delayed input, clock-unit mixing, source/session isolation, causal features and outcome-report availability (particularly Charging). Preserve Motor's distinct same-second source-member behavior; a blanket global monotonic rule would be incorrect.
3. **P0 integrity:** verify the 5 file-attestation hashes/bytes/records on actual five-package output after deliberate delete/edit/reorder in a controlled copy.
4. **P1 reproducibility:** run the exact same approved source/model/code/Python scenario in two separate directories and execute compare_g5_runs.py. A byte match establishes engineering replay repeatability *only*. A mismatch requires per-model/hardware investigation, not an automatic health claim.
5. **P1 performance:** report sample count and sampled peak RSS of the visible process tree, plus platform, actual wall times, throughput denominator (verified runtime records), step duration and limits; do not infer live inference latency or exact maximum RAM from polling.
6. **P1 demo:** record tasks and unsupported paths; publish only redacted source-separated summary and private-local procedure, not raw ZIPs, logs or per-asset predictions.

## Newly identified reliability gap and change in this PR

An optional profiled run could previously report success if the child G5 script exited 0 and wrote a small passed-like summary, even with **zero readable RAM samples**. This incorrectly suggested memory had been measured. The new check requires positive RSS sample count and a complete, explicitly source-separated G5 success summary. Regression tests cover zero samples and incomplete summaries; pass/fail for this audit's latest head is pending CI.

## Scientific gates, independent of CI

- Battery anomaly: freeze exact positive event definition, adjudicated dates, matched controls, aligned original telemetry and a genuinely independent physical-EV cohort. Brand2/3 development results cannot be used as external success. INL reference-capacity is not equivalent to battery-fault outcomes.
- Motor, Inverter: actual EV-domain transfer or independently justified physical bridge, additional devices/assets, original units and failures; compare to appropriate baselines and honestly retain negative results.
- Thermal: actual cooling-fault labels and measured inputs for relevant actuators, a held-out EV cohort and calibrated thresholds before 'overheating' claims.
- Charging: unseen-station and prospective report-availability assessment, known EV identities if a vehicle claim is intended, termination-code labels kept distinct from diagnosed failures.

## Decision

**Do not merge or close G5/G6 yet.** First demonstrate the source/package-exact G5 run; separately design a narrow source-family adapter and frozen-model router, then verify new-input behavior and repeatability on real sources. Keep the scoped scientific research achievements but present them as research, not independently validated EV diagnosis.

## Evidence links

- [Master Plan, 19 Oct 2026](../../plans/00_master_plan.pdf)
- [Current G5/G6 plan](../../plans/RESEARCH_PROTOTYPE_G5_G6.md)
- [Capability registry](../../plans/capability_registry.csv)
- [Current G5 offline scenario](../../docs/G5_OFFLINE_SCENARIO.md)
- [Battery runtime](../../docs/BATTERY_RUNTIME.md), [Motor](../../docs/MOTOR_RUNTIME.md), [Inverter](../../docs/INVERTER_RUNTIME.md), [Thermal](../../docs/THERMAL_RUNTIME.md), [Charging](../../docs/CHARGING_RUNTIME.md)
- [Open engineering checklist #15](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/15) and [scientific Battery issue #6](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/6)
