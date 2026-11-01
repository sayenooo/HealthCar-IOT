# Next experiment draft — not trained or accepted

Evidence: the posthoc audit of 19 persistent NC2023 development misses, and the source
paper's description of pre-failure curated charging histories and vehicle-level labels.

## Question

Do conditional voltage/temperature response features and robust tail pooling recover
information lost by marginal summaries, while keeping source-specific false alarms
within the original budget? Raw peaks alone are insufficient: the audit's descriptive
tail/sampling flags also occur in 33 normal EVs.

## Required controlled comparisons

1. Keep the previous whole-EV outer roles and normal-only fit/calibration separation.
2. Compare archived 256-hash sampling with a method that scores the complete clean
   history. Equalize EV training weight; do not use row count, duration, IDs, filenames,
   mileage or timestamps as predictive shortcuts.
3. Compare q90 pooling with a predeclared top-tail mean/sustained-residual statistic.
   All residual scaling and any healthy references must use normal FIT EVs only.
4. Model the response of voltage and temperature to current and SOC, including
   temporal relations. Compare with an appropriate persistence/conditional baseline.
   Any learned transforms or feature selection stay inside the relevant fit role.
5. Define QC before training: handle max_temp<min_temp, missing signals, and short
   discontinuities explicitly. Do not silently repair values, remove difficult
   anomalous EVs, or shrink the evaluation denominator to meet a target. Report
   unsupported/abstained inputs and coverage as well as detection metrics.
6. Register a finite candidate list and selection rule before evaluation. Preserve
   every result. Do not select per-profile winners using outer outcomes.

Original gates remain AUC>=.75, recall>=.70, FPR<=.10, AP above prevalence for each
claimed profile. All 347 NC2023 EVs remain disclosed development data, including raw
fragments not previously sampled. A successful result here would still require a
fresh compatible physical-EV cohort, locked model/input contract and independent test.

DTI is not scored by this draft. Source mapping, preprocessing/scalers and physical
identity independence still require clarification. No failure date, failure probability
or live pack SOH becomes validated through these experiments.
