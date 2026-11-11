# Inverter research checkpoint

Selected A/B experiments were executed on **four laboratory IGBT devices**. This is not whole-EV inverter validation.

- A: current Vce MAE **0.1240 V** vs **0.1265 V** reference; about **1.9%** improvement, below the 5% gate; interval coverage **80.9%**.
- B: future Vce selected persistence in every fold; MAE **0.1234 V**. No added ML improvement is claimed.

Read the [research report snapshot (RU)](evidence/research_report_ru.md). The [full execution package](https://chatgpt.com/library?file_id=libfile_a78f151b18888191acdfab7fff633fd4&account_id=personal) retains the source data, trained models and large results; it requires access to the project owner's files. Execution/preparation scripts, pinned requirements, protocols and source metadata are now versioned here. Original import hashes and subsequent repository changes are tracked separately; see [IMPORT_PROVENANCE.json](IMPORT_PROVENANCE.json).

Next: compatible EV inverter measurements, physical-unit holdouts, field outcomes and uncertainty calibration. See the [milestone matrix](../../docs/COMPONENT_MILESTONES.md).

## Run the checks

Use the [common offline runner](../../docs/COMPONENT_RUNNER.md) from the repository root. It verifies the five original archive hashes, creates isolated working copies and runs the repository implementations against their frozen artifacts. No model weights or large third-party data files are committed. The existing script entry points remain under `scripts/`; training/fetching is opt-in and is not invoked by the common runner.

The [capture-feature runtime](../../docs/INVERTER_RUNTIME.md) now executes both frozen tasks directly into the shared result API. See [11 November replay evidence](../../reports/inverter_runtime_20261111/README.md).
