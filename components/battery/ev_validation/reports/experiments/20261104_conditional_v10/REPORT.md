# Conditional battery response v10 — completed 4 November 2026

**Decision: Battery EV Validation remains ACTIVE. No variant passes all three profiles.**

Eight fixed variants were run on all 347 disclosed development EVs, using 700,582 source snippets. After predefined QC and duplicate removal, 699,199 snippets remained. All vehicles had usable data. Code/protocol were committed before results at `4eb54adc7ef0375bc2d4fc01678cd2e80b6f95a0`. No post-result tuning was performed.

## Reference comparison with v9

The same Ridge/full/q90 variant is shown for every profile to make comparison readable; this is not selection of a deployment winner. v9 used a different model and preprocessing. Only within-v10 ablations isolate the history/pooling changes.

| Profile | v9 recall | v10 recall | v10 FPR | v10 AUC | v10 AP | Numeric development gates |
|---|---:|---:|---:|---:|---:|---|
| brand1 | 56.67% | 73.33% | 7.74% | 0.847 | 0.612 | Met |
| brand2 | 50.00% | 50.00% | 12.12% | 0.823 | 0.623 | Not met |
| brand3 | 55.56% | 0.00% | 7.69% | 0.591 | 0.121 | Not met |

## Every fixed variant

| Profile | Variant | TP / anomalies | FP / normal | Recall | FPR | AUC | AP | Gates |
|---|---|---:|---:|---:|---:|---:|---:|---|
| brand1 | constant_full_q90 | 19/30 | 11/168 | 63.33% | 6.55% | 0.807 | 0.584 | False |
| brand1 | constant_full_tail10 | 18/30 | 13/168 | 60.00% | 7.74% | 0.805 | 0.587 | False |
| brand1 | constant_sample256_q90 | 19/30 | 12/168 | 63.33% | 7.14% | 0.817 | 0.583 | False |
| brand1 | constant_sample256_tail10 | 18/30 | 12/168 | 60.00% | 7.14% | 0.820 | 0.604 | False |
| brand1 | ridge_full_q90 | 22/30 | 13/168 | 73.33% | 7.74% | 0.847 | 0.612 | True |
| brand1 | ridge_full_tail10 | 18/30 | 16/168 | 60.00% | 9.52% | 0.826 | 0.594 | False |
| brand1 | ridge_sample256_q90 | 22/30 | 14/168 | 73.33% | 8.33% | 0.852 | 0.608 | True |
| brand1 | ridge_sample256_tail10 | 19/30 | 13/168 | 63.33% | 7.74% | 0.835 | 0.607 | False |
| brand2 | constant_full_q90 | 7/16 | 4/33 | 43.75% | 12.12% | 0.800 | 0.591 | False |
| brand2 | constant_full_tail10 | 7/16 | 3/33 | 43.75% | 9.09% | 0.799 | 0.624 | False |
| brand2 | constant_sample256_q90 | 7/16 | 4/33 | 43.75% | 12.12% | 0.797 | 0.584 | False |
| brand2 | constant_sample256_tail10 | 8/16 | 3/33 | 50.00% | 9.09% | 0.814 | 0.654 | False |
| brand2 | ridge_full_q90 | 8/16 | 4/33 | 50.00% | 12.12% | 0.823 | 0.623 | False |
| brand2 | ridge_full_tail10 | 7/16 | 2/33 | 43.75% | 6.06% | 0.809 | 0.643 | False |
| brand2 | ridge_sample256_q90 | 8/16 | 4/33 | 50.00% | 12.12% | 0.823 | 0.620 | False |
| brand2 | ridge_sample256_tail10 | 7/16 | 2/33 | 43.75% | 6.06% | 0.809 | 0.643 | False |
| brand3 | constant_full_q90 | 0/9 | 4/91 | 0.00% | 4.40% | 0.620 | 0.125 | False |
| brand3 | constant_full_tail10 | 1/9 | 4/91 | 11.11% | 4.40% | 0.559 | 0.117 | False |
| brand3 | constant_sample256_q90 | 0/9 | 5/91 | 0.00% | 5.49% | 0.646 | 0.127 | False |
| brand3 | constant_sample256_tail10 | 1/9 | 4/91 | 11.11% | 4.40% | 0.562 | 0.117 | False |
| brand3 | ridge_full_q90 | 0/9 | 7/91 | 0.00% | 7.69% | 0.591 | 0.121 | False |
| brand3 | ridge_full_tail10 | 1/9 | 8/91 | 11.11% | 8.79% | 0.549 | 0.121 | False |
| brand3 | ridge_sample256_q90 | 0/9 | 7/91 | 0.00% | 7.69% | 0.591 | 0.127 | False |
| brand3 | ridge_sample256_tail10 | 1/9 | 8/91 | 11.11% | 8.79% | 0.557 | 0.105 | False |

## Findings and limits

- Brand1: Ridge/q90 reaches 22/30 anomalies, both with full history and the 256 sample. Full history changes false positives from 14 to 13. The improved recall cannot be attributed to full-history scoring alone.
- Brand2: no variant exceeds 8/16 anomalies. Ridge/q90 also exceeds the 10% false-positive budget.
- Brand3: variants detect at most 1/9 anomalies and all have AUC below 0.75. This response representation is inadequate for that profile.
- Tail pooling does not provide a consistent improvement. No profile-specific winners or thresholds were chosen from outer outcomes.
- Brand2 QC excluded 1,144 inverted-extrema fragments and 239 cross-vehicle duplicate occurrences; brand1/brand3 had no exclusions under these rules.
- 177 independent checks pass: frozen identities, roles, denominator coverage, saved metric arithmetic, fit/calibration isolation under outer-data perturbation, pooling and abstention. This does not constitute independent EV validation.
- Source channels retain the published source representation. Endpoint deltas describe a completed snippet; they do not establish prospective onset, live SOH or a failure date.

## Next decision

Keep the earlier v9 evidence; do not replace it globally with v10. Investigate why brand2/brand3 anomalies are not separated by these conditional residuals, compare missed vehicles against v9, and register a new hypothesis before running another model. Full-history ingestion and the fixed evaluator are now implemented. An independent compatible physical-EV cohort remains required; DTI remains unscored pending its input/identity contract.

See [protocol and reproduction](../../../docs/CONDITIONAL_RESPONSE_V10.md), `comparison.csv`, `predictions.csv`, `roles.csv`, `summary.json` and `verification.json`.
