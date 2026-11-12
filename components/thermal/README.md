# Thermal research checkpoint

Selected A/B temperature experiments were executed on **four CUPRA Born**.

- 10 s monitoring: MAE **0.286 °C** vs **0.292 °C**, **2.1%** improvement, below the 5% gate.
- 30/60/120 s prediction: MAE improvements **17.2% / 25.9% / 34.1%**.
- Verified cooling-fault labels and pump/fan channels are absent. Temperature forecasting does not diagnose cooling defects.

Read the [verification report snapshot (RU)](evidence/research_report_ru.md). The [full execution package](https://chatgpt.com/library?file_id=libfile_2c27cf51749c8191a77940a0db0e80e8&account_id=personal) retains the source data, trained models and large results; it requires access to the project owner's files. Execution/preparation scripts, pinned requirements, protocols and source metadata are now versioned here. Original import hashes and the subsequent read-only-import change are recorded separately; see [IMPORT_PROVENANCE.json](IMPORT_PROVENANCE.json).

Next: broader physical-EV holdouts, missing cooling channels and verified failure outcomes. See the [milestone matrix](../../docs/COMPONENT_MILESTONES.md).

## Run the checks

Use the [common offline runner](../../docs/COMPONENT_RUNNER.md) from the repository root. It verifies the five original archive hashes, creates isolated working copies and runs the repository implementations against their frozen artifacts. No model weights or large third-party data files are committed. The existing script entry points remain under `scripts/`; training/fetching is opt-in and is not invoked by the common runner.

The [Thermal runtime](../../docs/THERMAL_RUNTIME.md) connects the frozen models to the common result API, with recording-segment history, timestamp/freshness checks and delayed monitoring assessment. This engineering boundary preserves the original research outcomes.
