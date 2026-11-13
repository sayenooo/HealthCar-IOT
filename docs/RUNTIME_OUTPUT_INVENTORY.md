# G5: inspect actual five-component research runtime outputs

This is the **second source-aware G5 research-demonstration increment**, after [saved-result playback](RESEARCH_REPLAY.md). It consumes the **actual newly computed normalized runtime result files** from the existing offline component runner, groups them separately by component/task/original source type, checks their semantics, and produces one readable report.

**It does not run a new model, orchestrate sensor-to-model inference, connect to a real vehicle, combine physical cars, or establish independent Battery G6 validation.** The source-to-model runner still requires the five original pinned research packages; its prior full 12-step original execution is documented in [component runner](COMPONENT_RUNNER.md).

## Run after the original research check

First execute the unchanged full offline verification on five original pinned packages:

```bash
python scripts/run_component_checks.py \
  --packages-dir /path/to/original-packages \
  --work-dir /path/to/new-component-run
```

If and **only if** the runner prints PASS for all 12 steps and writes five `*_runtime_results.jsonl` files, run:

```bash
python scripts/report_verified_runtime_outputs.py \
  --work-dir /path/to/new-component-run \
  --output-dir /path/to/new-runtime-report
```

Requires Python 3.11+ and the repository itself; the **post-run inventory** uses only the Python standard library. It does **not** download third-party data, unpickle models, fit a model or change inputs.

Outputs (the destination must not exist and must be outside the original work directory):

- `summary.json` — checksummed references to the runner summary and five consumed runtime files, counts of available/unavailable results, source-asset/session/clock identity counts, each separate component/task/horizon/source domain, and bounded **redacted research-only examples** (status, horizon, original recommendation and notification flags; no source pseudonym, exact timestamp, per-vehicle measured value or predicted value).
- `report.md` — readable grouped component counts and the research limitations.
- No merged time series, synthetic one-car profile, overall vehicle health score, raw event stream or per-vehicle inference output is generated.

## Verification and supported behavior

The command **must see the original 12 ordered steps** (including all five runtime verifiers, interface and adapter), each with `passed` and `exit_code=0`. Any incomplete check, failed or altered summary, missing/empty runtime output, malformed JSONL, unsupported task/target/unit/horizon, incorrect component, forged result scope or physical failure probability aborts.

For every normalized record the inventory reconstructs the legacy task event and checks that the **existing `healthcar.component_result.v1` adapter produces exactly the same result**. This revalidates the task meaning rather than trusting a filename. It preserves the original source's time basis (cycle index, elapsed seconds, naive source timestamps, etc.); clock order is checked **only within the original source/asset/session/task/horizon**, and no synchronization between distinct physical EVs, lab cells, devices or charging stations is attempted.

If a model was unavailable for warmup or incomplete inputs, it stays unavailable with null prediction/risk and no notification. Original recorded notifications are counted as **research review decisions**, not diagnoses or repair instructions. The charging-session risk task retains the source-defined event of coded technical termination within 30 minutes, **not physical EV failure probability**.

**Integrity caveat:** the runner's `summary.json` is a declared verification pass and carries original package SHA-256 and code hashes, but does **not** cryptographically pin the subsequent bytes of all five runtime JSONL files. This separate inventory computes and publishes the hashes of the **files as consumed**, checks normalized semantics, but does **not itself re-execute the upstream models or reverify each third-party archive**. Thus the command cannot claim new source-level provenance merely from its output.

If an event fails after a previously scanned file, the new run directory gets `summary.json` with `status=failed` and `do_not_consume=true`, **no successful `report.md`**. The original runner files are never changed. It refuses to overwrite a prior report.

## Demo and remaining work

The tests use the already recorded **15 original source-event examples** (5 components, 11 task types, warmup and available cases) to form **synthetic completed-runner wrappers** for unit tests. The tests do **not** mean that the five full package models were re-run in GitHub CI. Positive notification and tamper examples are deliberately synthetic regression tests.

The next **actual G5 system** increment remains one common scenario runner that loads original per-component inputs and their **trusted frozen model package references**, invokes the five source-bound runtime objects, and verifies missing-input/recovery/causal states. This post-run reporting feature is not that raw-source-to-model orchestration and does not close G5/G6 by itself. No independent passenger-EV fault labels or true SOH reference have been established by this change.
