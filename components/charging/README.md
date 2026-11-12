# Charging research checkpoint

Selected A/B experiments cover two separate source domains.

- A: controlled current-response MAE **0.1083 A** vs **0.1100 A**, **1.54%** improvement, below the 5% gate.
- B: a technical termination code within 30 minutes of session start; Brier **0.08010** vs **0.09096**, **11.94%** improvement on **155,841** future sessions. Warning precision/recall **51.1% / 42.3%**.
- All **92** test stations already occurred in training. Physical EV identities are unavailable. A termination code is not a diagnosed EV/charger defect.

Read the [research report snapshot (RU)](evidence/research_report_ru.md). The [full execution package](https://chatgpt.com/library?file_id=libfile_8ff3b5ae5f1081918290d83cf977cd60&account_id=personal) retains the source data, trained models and large results; it requires access to the project owner's files. Execution/preparation scripts, pinned requirements, protocols and source metadata are now versioned here. Original import hashes are retained; two helpers now create output directories only inside `main()`, making inference imports read-only. See [IMPORT_PROVENANCE.json](IMPORT_PROVENANCE.json).

Next: unseen-station evaluation, confirmed physical EV identities and failure causes. See the [milestone matrix](../../docs/COMPONENT_MILESTONES.md).

## Run the checks

Use the [common offline runner](../../docs/COMPONENT_RUNNER.md) from the repository root. It verifies the five original archive hashes, creates isolated working copies and runs the repository implementations against their frozen artifacts. No model weights or large third-party data files are committed. The existing script entry points remain under `scripts/`; training/fetching is opt-in and is not invoked by the common runner.

The [Charging runtime interfaces](../../docs/CHARGING_RUNTIME.md) now compute shared results from source-bound snapshots and explicitly available completed-session history. See [runtime verification](../../reports/charging_runtime_20261112/README.md). Models, thresholds and research acceptance remain unchanged.
