# Source-aware research playback

The first G5 increment provides one command and one readable report for saved results from all five components. It is **saved-result playback**, not new model inference, a complete G5/G6 implementation, live monitoring or independent EV validation.

```bash
python scripts/run_research_replay.py \
  --manifest examples/research_replay/scenario.json \
  --output-dir /tmp/healthcar-research-demo
```

Use a new output directory each time. Only the Python standard library is needed. The command writes `summary.json`, `report.md` and one normalized JSONL per declared source stream. A nonzero exit and failed summary mean the run must not be consumed as complete; `.partial` files are diagnostic only. Earlier completed streams do not make a failed run successful. Rerun into a new directory after correcting the inputs.

## Included evidence

The example contains 15 unmodified representative events (11 available, four unavailable) covering all five components and eleven result tasks. These are sparse source excerpts, not full continuous traces or new validation samples. `examples/research_replay/provenance.json` preserves original file hashes and line numbers from the existing test fixture. No notification-positive example is included; this demo does not verify positive-alert presentation.

## Scenario contract

`healthcar.saved_replay.v1` requires mode `saved_result_playback`. Each stream declares a unique alphanumeric/underscore ID, a relative input path within the manifest directory, SHA-256, exact identity (component, asset ID, source ID, asset type, evidence domain), original clock basis and exhaustive task list. Fields and identities are checked against the existing task-aware result API. Different evidence scopes may have separate streams even for the same source asset.

Input order is preserved. Assessment times must strictly increase within each stream/task/horizon; duplicates, unknown assessment times and out-of-order inputs fail. Equal times for different tasks/horizons are allowed. This is a task-sequence check, not proof of global chronological order, acquisition freshness or cross-source synchronization. Clock conversion, interpolation, sorting and physical-asset merging are not performed.

Saved warmup/missing-input results retain unavailable status and null predictions; malformed or missing files fail instead of producing healthy results. Original recommendations and notification decisions are retained without new alert thresholds. The report includes representative results per task/status, not every event, and separates current observations from forecasts. JSONL retains all results and their model metadata; the manifest/source/output hashes make playback reproducible.

## Remaining G5/G6 work

- Route source inputs and model references through the actual component runtimes under a common scenario command; this playback command does not load models.
- Extend scenarios to full source sequences, positive notifications and runtime failures, delayed inputs, recovery and state isolation.
- Measure end-to-end performance on declared workloads and publish a complete system demonstration.
- Retain separate Battery lab SOH and NC2023 workflows, and all independent EV acceptance gaps.

See [G5/G6 criteria](../plans/RESEARCH_PROTOTYPE_G5_G6.md). The complete twelve-step component verification remains earlier evidence; this smaller demonstration does not replace it.
