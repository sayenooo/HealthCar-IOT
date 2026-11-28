# M04 — contextual advisory agent

A deterministic autonomous policy runs on each accepted model result, in saved-result and fresh-inference modes. It observes model output and (in inference mode) the corresponding verified measurement; analyzes up to five result records in the same run, stream, task, horizon and evidence identity; decides an advisory action; persists its evidence and recommendation; and waits for the next result to reassess.

- Original model notifications always retain early_warning.
- Original review flags trigger inspection recommendations; two or more consecutive flags receive a repeated-review explanation.
- Unavailable results request additional observations; prior flags remain explicitly unresolved.
- Unflagged results continue monitoring, with recent review history retained.
- Neither new warnings nor physical failure probabilities are invented. No new calibrated anomaly threshold, LLM, control command or cross-vehicle aggregation is introduced.

The five-record window and two-consecutive-review explanation are engineering policy choices, not validated clinical/physical failure thresholds. Original result values and flags are unchanged. Model results and agent decisions remain atomic in SQLite. Legacy inference decisions are preserved during restart; new decisions carry contextual-agent-v2. Unit tests use constructed policy fixtures, not scientific validation. Full MQTT-to-ML execution still requires original archives and a broker.
