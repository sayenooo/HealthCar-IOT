# Inverter research checkpoint

Selected A/B experiments were executed on **four laboratory IGBT devices**. This is not whole-EV inverter validation.

- A: current Vce MAE **0.1240 V** vs **0.1265 V** reference; about **1.9%** improvement, below the 5% gate; interval coverage **80.9%**.
- B: future Vce selected persistence in every fold; MAE **0.1234 V**. No added ML improvement is claimed.

Read the [research report snapshot (RU)](evidence/research_report_ru.md). The [full execution package](https://chatgpt.com/library?file_id=libfile_a78f151b18888191acdfab7fff633fd4&account_id=personal) is the separate code/data source; it requires access to the project owner's files. This directory currently contains the report, not a complete runnable implementation.

Next: compatible EV inverter measurements, physical-unit holdouts, field outcomes and uncertainty calibration. See the [milestone matrix](../../docs/COMPONENT_MILESTONES.md).
