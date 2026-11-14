# G5 Windows _007/_008: confirmed Charging reference *content* divergence

**Status: FAILED / DO NOT CONSUME.** Based on the actual Windows output captured
14 November 2026. Do not report full G5 or G6 PASS.

## Evidence from the local two-run harness

| Check | _007 | _008 |
| --- | --- | --- |
| Original ZIP integrity | 5/5 verified | 5/5 verified |
| Local Python 3.12 pinned dependencies | verified | verified |
| Repository-wide pytest | previously 815 pass / 17 skip | **854 passed / 21 skipped** |
| Original component steps | 9 of 12 passed | 9 of 12 passed |
| First failing step | **charging_runtime** | **charging_runtime** |
| Second full replay | not started | not started |
| Two-run result | failed / 0 completed | failed / 0 completed |

Read-only archival comparison of original versus working-copy reference files:

| Frozen reference | _007 working copy | _008 working copy |
| --- | --- | --- |
| Thermal JSONL | byte-identical | byte-identical |
| Charging monitoring JSONL | byte-identical | byte-identical |
| Charging session-risk JSONL | **content_difference** | **content_difference** |

The *original* session-risk hash is:

`bca2a17b5405ba7911c61b1a573565e03dbd7b8530b82f7fc6f62edbe00535a7`

Both _007 and _008 emitted this **different** session-risk hash:

`9e8581489ec38eb829e539fb24ce61d7c41bfb6fa432ac5c19c64e2bba300abe`

**Critically, newline normalization did NOT reconcile these files**
(`normalized_sha256_match=false` in both). Earlier reasoning that LF/CRLF
alone explained the Charging failure was incorrect. A pure newline fix cannot
resolve this actual field/content difference. Further edits to references,
original model artefacts, protocol, acceptance thresholds, or SHA registries
are **not allowed** as a quick workaround.

## Why this happens before Charging Runtime runs

`run_component_checks.py` extracts each frozen source ZIP into an isolated
work copy, overlays three exported-reference writers, then executes
`charging_session_risk` before `charging_runtime`. The session-risk verifier
at `components/charging/scripts/verify_session_risk.py` computes model
probabilities, writes a *new* `results/session_risk/healthcar_session_risk_results.jsonl`
in the extracted work copy, and completes with exit code 0.

The next stage, `scripts/verify_charging_saved_replay.py`, compares this
just-regenerated reference against the SHA pinned in
`components/charging/reference/runtime_sources.json` **before** loading or
running its frozen Charging runtime. The file changed. Because the source
mismatch is repeatable even with LF pinned, inspect **which values** changed
before redesigning the writer or choosing numeric acceptance semantics.

The original Charging research summary selected
`hist_gradient_boosting` with a calibrator; **floating-point prediction
drift is one hypothesis, not an established diagnosis**. The field-level
comparison below will distinguish precision-only numeric changes from
semantic values/decision changes or record-order differences.

## Read-only field-level forensic (no model execution)

The branch includes `scripts/diagnose_g5_reference_content.py`, which opens
the approved ZIP (verifying its complete SHA-256) and the work-copy session-risk
JSONL **in binary read-only mode**, then streams all lines in tandem.

It outputs record counts, number of changed lines, changed field names and
counts, maximum numerical absolute differences by field, and the indices of
three affected lines. It deliberately never prints original record content,
asset IDs or personal data. It never rewrites, normalizes, or replaces data,
and `g5_acceptance_inferred=false` always.

On Windows, from the combined-fixes repository worktree:

```powershell
& "$env:LOCALAPPDATA\HealthCar-g5-pinned-python312\Scripts\python.exe" .\scripts\diagnose_g5_reference_content.py --packages-dir "$env:USERPROFILE\Documents\HealthCar_original_zips" --output-root "$env:USERPROFILE\Documents\HealthCar_g5_two_runs_008"
```

`recover_g5_g6_windows.ps1 -DiagnoseOnly -OldOutputRoot ...` also executes this
diagnostic on the selected previous output; the next failed full run will
include it automatically. Existing results must remain immutable.

**Validation of diagnostic itself:** 10 synthetic regression tests passed on
Python 3.13.5. On the actual archived Charging ZIP, copying the 155,841-line
reference to a separate temporary folder yielded 155,841/155,841 byte-identical
lines. Changing just one `estimate` value by 1e-9 in that isolated copy was
reported as one numeric field difference (correct source hash verified).
No actual _008 working-copy bytes were available to this analysis environment.

After analyzing the real difference, decide whether to repair an
unintended exporter transformation, prevent overwriting the frozen reference,
or explicitly compare independent replays at an existing scientifically
justified precision without relaxing frozen acceptance criteria.

G5 12/12 twice, scoped G6 `status=matched`, and independent field EV
validation remain OPEN.
