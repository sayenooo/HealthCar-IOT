# Charging research checkpoint

Selected A/B experiments cover two separate source domains.

- A: controlled current-response MAE **0.1083 A** vs **0.1100 A**, **1.54%** improvement, below the 5% gate.
- B: a technical termination code within 30 minutes of session start; Brier **0.08010** vs **0.09096**, **11.94%** improvement on **155,841** future sessions. Warning precision/recall **51.1% / 42.3%**.
- All **92** test stations already occurred in training. Physical EV identities are unavailable. A termination code is not a diagnosed EV/charger defect.

Read the [research report snapshot (RU)](evidence/research_report_ru.md). The [full execution package](https://chatgpt.com/library?file_id=libfile_8ff3b5ae5f1081918290d83cf977cd60&account_id=personal) is the separate code/data source; it requires access to the project owner's files. This directory currently contains the report, not a complete runnable implementation.

Next: unseen-station evaluation, confirmed physical EV identities and failure causes. See the [milestone matrix](../../docs/COMPONENT_MILESTONES.md).
