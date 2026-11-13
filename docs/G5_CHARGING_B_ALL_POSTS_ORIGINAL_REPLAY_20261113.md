# Charging B original frozen historical-source replay — 2026-11-13

## Executed original data and measured result

**PASS — 155,841 / 155,841 original archived normalized test events reproduced exactly** for all **92 / 92 charging posts** from the real Figshare 28182251 version 3 source, without refitting, PyArrow, or a Parquet-features cache. Frozen estimator: `hist_gradient_boosting`, with its archived frozen calibrator. **14,785** reproduced notification flags. This is one component B study, **NOT** the 12/12 complete G5 source scenario or real EV fault diagnosis.

The source archive and both nested members were SHA-256 checked **before unpickling the model**:

| Scope | SHA-256 |
|---|---|
| Original Charging research ZIP | `9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160` |
| Original Figshare nested `Dataset.zip` | `a97a1e13c0ab0b1dc5533266290b7fe557a563c28db3b53afc9f240f4d369181` |
| Frozen Charging B joblib model | `e059fa5cfb79db8d3535e37a2e5dab5cf8d0cced32bf88ec901b5ec5b79504a5` |

The original raw source contains **441,077 completed-session rows**, of which five had invalid/nonpositive durations under the frozen source preparation contract. The source history is rebuilt separately for each reported station. Original results were converted with the unchanged `adapt_result`, and their canonical JSON fingerprints were compared **exactly**, including float values and notification flags, to newly emitted `ChargingSessionRiskRuntime.step_many` events. No individual session events or station-level predictions were published.

### Bounded performance optimization (not a model change)

The old session history calculation rescanned every completed session for every issued forecast, producing a long-running 92-post replay. The new prefix path applies **only when every historical completion's report timestamp equals the session's recorded end**, the specific assumption of the original retrospective dataset.

For that case, it uses `np.searchsorted(..., side='left')` on strictly earlier source end times, 7-/30-day lower bounds and **integer** cumulative totals for technical and 30-minute target-coded completed outcomes. The prior-event feature and all other calendar/history features remain unchanged. If reports arrive late, `_history_fast` remains unset and the **original two-clock availability filter** runs unchanged; no future labels are made available.

3 new synthetic tests compare feature values exactly against an independent implementation of the original slow two-clock logic, including tied end times, strict exclusion at the start instant, delayed-report fallback, 7-/30-day boundaries, and cache invalidation when new sessions are recorded.

## Local audit reproduction

Run in the project root against your own locally approved research archive:

```bash
python scripts/audit_charging_risk_original_frozen.py \
  --archive "/private/HealthCar_Charging_Research_Experiments_Package(2).zip" \
  --output "/private/new_charging_risk_audit.json"
```

The original source/model/result file stays private. The command writes only a **new aggregate JSON** outside the source ZIP directory. Only successful complete 92-post replay produces an output. If any model/canonical event differs, or source hash fails, it refuses success. It is separate from the current Charging-A controlled power-quality laboratory model and separate from EV health monitoring.

## Still OPEN

- The Python environment used for this full Charging B historical replay was **Python 3.13.5**, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0, joblib 1.5.3. This is **not** the canonical G5 3.12 acceptance environment.
- Charging-A original 100ms current-response validation still requires the independently verified original model path; this audit did not replay it.
- G5 12/12, independently compared two full five-component G5 runs, G6 complete robustness and independent physical EV failure/control validity are **not** accepted.
- GitHub CI currently cannot allocate working runners, with job steps/logs unavailable. Local tests and source replay do not substitute for a green CI.
- The source has completed-only session reporting and unknown true outcome-report latency. Station technical termination risk is not physical battery, EV or charger-failure probability.

Keep this PR **Draft** pending current PR #14 integration compatibility review and CI recovery.


## Second fully independent complete run (scoped G6 reproducibility)

A second local execution of the original Charging B audit from the complete
original source ZIP independently read all 441,077 raw sessions, verified the
model and nested source ZIP hashes and reproduced all 155,841 test results
across 92 charging posts, with 14,785 notifications.

**Both persisted aggregate JSON reports were byte-for-byte identical** with
SHA-256:

7f524f51bd69ef264ee0ddba5bb92e357cc792ee27ecf4af7345345bf39336da

The second full run completed in **33.11 seconds** wall time, using **536,444 KB
maximum RSS** as reported by /usr/bin/time (~524 MiB). These are offline
measurements on one host and are not latency or RAM targets for a live EV.

The identity of two aggregate reports is **not** by itself proof of equality
of raw intermediate event stream order, but every one of 155,841 events was
individually matched to its own SHA-pinned original archived reference in
each run. This is limited to Charging B and does not establish G5/G6 five-source
acceptance or independent physical EV scientific validation.


## Full canonical event-stream attestation (subsequent hardening)

A follow-up independent **two-run original-source audit** checked the
source-derived, canonical, **ordered** stream of all **155,841 normalized
Charging B predictions**, not merely aggregate JSON reports. Each run:
- Started from the exact SHA-256-pinned **original 441,077-row source archive**
  and SHA-attested frozen model, executed all **92 source charging posts**,
  and individually matched all 155,841 records against source-archived
  normalized original references.
- Produced **the same ordered canonical normalized-event stream SHA-256**
  (UTF-8, JSON sort_keys, compact separators, one newline per event):

`610177f7efbcfb34a0dc62ac3edd98b5d27fd045c4b44e218845b01e0fd25b8c`

The two aggregate reports were also **byte identical**:
SHA-256 `5a31d9fd9d462a9a452eec4ba4e0e14e722ce15c2cf522a9b7e19e290849277d`.
One newer local run used approximately **36.63 s** wall / **540,968 KB** RSS,
the other **35.07 s** / **540,888 KB** (different from the earlier ~33s
run). Performance is local offline batch work, not on-board EV latency.

**New PR code guardrails:** input/output symlinks are rejected before
`Path.resolve()` (the old order could erase an input symlink); the audit now
emits `normalized_event_stream_sha256`, calculated from the same canonical
event bytes used in each archived-reference comparison. Added five additional
unit checks for symlinks, source tampering, precise float changes and stream
order; locally **28/28 PASS** including existing G5/G6/Thermal tests.
These observations concern the local original-source audit pipeline; the
GitHub hosted CI jobs remain red/unavailable, so merged CI acceptance is open.

No live EV fault incidence, charger hardware failure diagnosis, five-source
G5 12/12 or full G6 product acceptance is inferred.


## One-command fail-closed two-run G6 comparison

A separate read-only verifier now checks **two distinct independently
persisted** whole-source Charging B audit reports. It requires exact original
source and frozen-model digests, 92 posts, 441,077 source rows, 155,841 matched
normalized events in **each** run, 14,785 notification decisions, explicit
non-EV scope flags, and identical 64-character SHA-256 of both *ordered*
complete normalized event streams. It rejects incomplete reports, symlinks,
same-file aliases, forged source/model identity and changed counts.

```bash
python scripts/compare_charging_b_replays.py \
  --first /private/charging_b_original_run_1.json \
  --second /private/charging_b_original_run_2.json
```

**Actual check performed** on two newly generated full original-source
audits in the local environment: `status=matched`,
`events_compared_per_run=155841`, `charging_posts=92`,
`report_sha256_identical=true`, exact same ordered stream digest
`610177f7efbcfb34a0dc62ac3edd98b5d27fd045c4b44e218845b01e0fd25b8c`.

Latest local regression test scope: **33/33 PASS** — 23 earlier
Thermal/G5/G6/Charging tests, five newly added audit integrity tests,
five two-run comparison tests. CI has **not** passed because Actions
runner execution is still failing independently of local pytest.

**Acceptance distinction:** this comparer's success is *only* two complete
repetitions of the historical Charging B task on the *same* frozen original
dataset and model. It is not a complete two-run five-component G5/G6
integration, prospectively labeled charger failures, or physical EV fault
detection.


**Additional anti-forgery check:** the two-report verifier now also pins the
specific SHA-256 of the full original frozen-source canonical event stream
(`610177f7efbcfb34a0dc62ac3edd98b5d27fd045c4b44e218845b01e0fd25b8c`)
and rejects even *mutually matching* arbitrary user-supplied digest strings.
The same real two-run reports pass this strengthened comparison. This is not a
digital signature or proof that an arbitrary external reporter executed a
model: use only reports generated by controlled local original-source runs,
and treat the underlying ZIP/model file checks as part of the evidence chain.
