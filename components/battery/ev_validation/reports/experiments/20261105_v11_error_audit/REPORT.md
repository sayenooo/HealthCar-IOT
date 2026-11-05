# v11 error and selection audit — 5 November 2026

**Completed posthoc development diagnosis. Battery EV Validation remains ACTIVE.**

This audit reads the frozen v11 predictions and calibration scores. It trains no
models and changes no production decisions, thresholds, labels or acceptance
gates. All 347 EVs were previously exposed. Original evidence hashes are checked
before computing the audit.

## What blocks progress

| Profile | Primary TP / anomalies | Primary FP / normal | Missed by all six candidates | Descriptive union TP | Descriptive union FP |
|---|---:|---:|---|---:|---:|
| brand1 | 21/30 | 13/168 | 49, 91, 108, 184, 192, 197 | 24/30 | 31/168 |
| brand2 | 9/16 | 2/33 | 215, 219, 225, 239, 240 | 11/16 | 3/33 |
| brand3 | 6/9 | 7/91 | None | 9/9 | 15/91 |

The union alerts whenever any of the six saved candidates alerts. It is an
explanatory bound, **not an accepted ensemble**. Any policy that merely chooses
among these six existing binary decisions cannot exceed its recall. That claim
does not apply to retrained models, new representations or new calibration.

For brand2, even this bound is 68.75%, below the 70% gate (at least 12/16 needed).
Two primary misses, 243 and 247, are detected by other candidates; the remaining
five are shared misses. Switching among v11 candidates alone cannot pass brand2.

For brand3, the three primary misses are 405, 462 and 475. Each is detected by
another candidate, but the union produces 15 false alerts where at most 9/91 are
allowed. The predeclared combined-feature policy's 7/9 TP and 7/91 FP remain a
separate development comparison, not a replacement for the primary result.

## Selection audit

All 60 stored policy/fold choices were reconstructed from the saved inner scores.
Each source's primary policy selects four distinct methods across five outer
folds. Different training pools can legitimately select different models; this
alone does not prove a bug or quantify sampling uncertainty.

The inherited ranking's `feasible` flag checks FPR, AUC and AP, **not recall**.
All five selected brand2 candidates are inner-feasible, yet all five have inner
recall below 70% (30.77–69.23%). Brand3 has four of five below 70%; brand1 has
three. Thus a selection flag must never be interpreted as passing all gates.
The final v11 gate already checks recall correctly; no acceptance bug was found.

`inner_rankings.csv` records all 90 candidate/fold rows; `selection_and_calibration.csv`
joins each primary selection to its actual held-out counts. These folds overlap
in training and are not independent statistical replicates.

## Calibration influence, with the fitted model held fixed

For each primary fold, remove each normal calibration score once and recompute
the unchanged finite-sample 90% threshold. Evaluate whether the existing outer
decisions would change. This diagnoses sensitivity; it does not authorize
dropping calibration EVs, selecting a favorable threshold or claiming a new test.

| Profile | Normal calibration EVs per outer fold | Original threshold order | Anomalies with a decision change under some deletion | Normal EVs with a decision change |
|---|---:|---:|---|---|
| brand1 | 47–48 | 44–45 | 184 | 11, 81 |
| brand2 | 10 | 10 (maximum) | 247 | 202, 235 |
| brand3 | 26 | 25 | 462, 475 | 434, 453, 464 |

Brand2 uses only 10 calibration normals; its maximum is the mathematically
specified threshold. Deleting one score can affect EV 247, but none of the five
shared misses changes its primary decision under any single deletion. This
limited diagnostic does not establish that calibration is irrelevant, or that
the shared misses represent a particular physical fault.

Brand3 has two threshold-sensitive misses. The same sensitivity affects three
normal EVs. The audit supports investigating selection/calibration stability,
not relaxing the FPR limit.

## Concrete next work

1. **Prioritize the five shared brand2 misses.** Inspect their full clean source
   histories and documented label scope, alongside all normal EVs and the other
   anomalies. Record coverage, QC exclusions, operating-condition support and
   whether anomalous behavior is localized in snippets or absent from recorded
   channels. Keep identifiers source-scoped. Do not infer a physical fault from
   these scores or silently remove/relabel hard examples.
2. Compare the original features' 256-snippet sampling with full-history feature
   summaries. v11 response features already use full clean histories; merely
   rerunning that response extraction is not a new signal. A loss of information
   in the original sampling is a hypothesis to investigate, not a finding here.
3. If a measurable representation or stability hypothesis emerges, register a
   finite comparison with unchanged vehicle-level separation and gates before
   execution. Do not rerun the same candidate selector expecting it to recover
   the five common misses. Retain all negative results.
4. For final acceptance, obtain a compatible cohort of new physical EVs and freeze
   the complete procedure before evaluating it. Additional snippets of these
   347 EVs are not an independent cohort. DTI remains unscored pending the
   documented channel, scaler and identity clarifications.

No v12 training or independent-cohort evaluation is claimed by this audit.
INL capacity PASS_SCOPED and the other component evidence are unchanged.

## Reproduce

From `components/battery/ev_validation`, with its pinned requirements installed:

```bash
python scripts/audit_feature_augmentation_v11.py --check
python scripts/audit_feature_augmentation_v11.py --out /path/to/new_empty_audit
```

The first command verifies the input evidence manifest and regenerates all six
numeric artifacts, requiring exact agreement with the committed files. The
second writes to a new empty directory; completed artifacts are not overwritten.
Raw archives are not needed for this saved-score audit.

Files: `summary.json`, `vehicle_diagnosis.csv`, `fixed_candidate_metrics.csv`,
`inner_rankings.csv`, `selection_and_calibration.csv`,
`calibration_loo_influence.csv`. Original [v11 results](../20261105_feature_augmentation_v11/REPORT.md)
remain the authoritative experiment outcome.
