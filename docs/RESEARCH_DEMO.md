# G5 research demo — verified, source-aware component evidence

This reporting layer presents the **existing five frozen research runtimes** side by side. It never joins their physical assets into one imaginary EV, changes a model, fits a threshold, uses future labels, or turns missing measurements into a healthy state. It does **not** satisfy G6 final validation.

## Prerequisite: complete twelve-step checkpoint

Using Python 3.11 or 3.12 and the **five original pinned archives** in `components/research_packages.json`:

```bash
python -m pip install -r requirements-integration.txt
python scripts/run_component_checks.py \
  --packages-dir /path/to/five-original-zips \
  --work-dir /path/to/new-healthcar-check \
  --timeout 1800
```

Check the exit code and `/path/to/new-healthcar-check/summary.json`. All 12 named steps must have `status: passed` and `exit_code: 0`. Do not use the November 11-step checkpoint as proof of this new 12-step run. The standalone source datasets and model files remain outside GitHub; this command cannot run without their trusted archives.

## Build demo (read-only)

```bash
python scripts/build_research_demo.py \
  --runner-dir /path/to/new-healthcar-check \
  --output-dir /path/to/new-healthcar-demo
```

The script reads the five already-normalized runtime streams:

- `battery_runtime_results.jsonl` — original BMW voltage scope; NOT battery pack SOH or NC2023 anomaly validation.
- `motor_runtime_results.jsonl` — laboratory bearing monitoring and vibration indicator.
- `inverter_runtime_results.jsonl` — laboratory IGBT monitoring and Vce forecast.
- `thermal_runtime_results.jsonl` — CUPRA Born temperature monitoring and 30/60/120-second forecasts.
- `charging_runtime_results.jsonl` — controlled signed-current expectations and technical session termination-code risk.

Results:

- `README.md` — five component sections, task counts, unavailable reasons and known scientific limitations. No overall vehicle health or fault probability.
- `summary.json` — 12-step checkpoint names, pinned-package SHA-256, full runtime-stream SHA-256, per-task/status counts, per-source-lane counts and bounded representative results. Separate source identity and clock basis are preserved.

The script refuses a failed/incomplete 12-step checkpoint, missing/interrupted or malformed runtime stream, a cross-component record, and unsupported physical-failure claims. The runner now records `runtime_stream_sha256` for each of the five normalized output streams in its `summary.json`; the demo refuses a missing manifest or any mismatch (including a stream changed after the verified checkpoint). Old 11-step checkpoints and 12-step summaries lacking these hashes are deliberately not eligible. It refuses an existing destination and any output directory nested inside the original runner evidence. It does not write to source archives or change research thresholds. Only one bounded example per task/status is retained in JSON; complete runtime streams are not recopied.

`research_demo_ready` means that **independent retrospective source streams can be presented together**, not that they were collected from one EV. To move to G6, obtain compatible physical EVs (including independent fault/service outcomes), establish real source synchronization and missing-data behavior, evaluate prospective owner-facing decisions and document acceptance by component A/B task. The Battery independent-EV validation gate remains open.
