# HealthCar | 5-minute BDAPP defense script and Q&A

## Speaker script (about five minutes, practice aloud)

**Slide 1 — Title (20 sec).** Hello, today I am presenting HealthCar, a machine-learning research project on electric-vehicle health monitoring and predictive maintenance. The goal is to assess what can be learned reliably from the data we actually have, rather than claim that unlabeled sensor anomalies are diagnosed vehicle failures.

**Slides 2–4 — Goal, data and architecture (55 sec).** HealthCar has two separate research branches. Module A analyzes real BMW i3 trip telemetry and estimates expected contemporaneous battery power. Module B studies capacity degradation on NASA and CALCE laboratory cells. These data belong to different physical batteries, so the system keeps asset provenance and prevents cross-asset diagnoses. BMW data comprise eight trips and 563 derived ten-second windows. The laboratory studies use four NASA cells and six external CALCE cells.

**Slides 5–7 — Field EV findings (65 sec).** I used leave-one-trip-out evaluation: each BMW trip was entirely excluded from the corresponding model training. The pooled MAE was 2.552 kilowatts, compared with 8.087 for a median-power baseline. However, there were 39 global-threshold versus 55 speed-aware research flags; the more complex strategy generated more flags, not fewer. These are review candidates, not confirmed faults. Without fault labels, I cannot report fault precision or false-fault-alert rates.

**Slides 8–10 — Lab prediction and external evaluation (90 sec).** For NASA, I performed leave-one-cell-out predictions one, five and ten cycles ahead. Selected-model MAE was 0.469, 1.259 and 1.646 percentage points of SOH respectively. I compared that with persistence at every horizon. On six different CALCE cells, NASA-derived fixed intervals covered roughly 91–92 percent of outcomes. An adaptive approach reached 93 percent but widened the intervals considerably. For a laboratory 80-percent-SOH threshold, a simple drift forecast flagged 31 of 40 overlapping positive origins within ten cycles. Those 40 windows represent just four independent crossing events.

**Slides 11–12 — Scientific contribution and close (70 sec).** The contribution is a reproducible two-branch research workflow with clear provenance, leave-asset-out validation, baselines, interval checks and machine-enforced evidence gates. The important negative finding is that complex methods do not automatically improve reliability. Before any vehicle-level predictive maintenance claim, HealthCar needs longitudinal sensor and service logs from the same EVs with confirmed failures. Thank you.

## Likely professor questions

**Q: Is this genuinely a prediction project?** Yes. Module B predicts future laboratory capacity and evaluates impending threshold crossings. Module A uses ML estimation and anomaly screening, but **does not** independently predict future EV failures.

**Q: What is the target variable?** BMW: contemporaneous operating battery power derived from aggregate voltage/current. NASA/CALCE: future lab discharge-cycle SOH, normalized to the first measured cycle.

**Q: Why separate datasets?** Joining unrelated laboratory and EV assets would create fictitious health labels, a fundamental scientific error. This is a modular research prototype, not an already-integrated vehicle diagnosis model.

**Q: Are there confirmed fault labels?** No. Anomaly alerts are not classified faults; no failure precision, F1, recall or probability is claimed.

**Q: How was leakage prevented?** Hold out entire trips/cells, calibrate only on training-associated assets, keep future measurements out of issued forecasts, and test for cross-asset claim rejection.

**Q: What is your strongest result?** Clear held-out BMW power baseline improvement and reproducible lab SOH prediction on unseen cells, plus an external cross-laboratory uncertainty audit.

**Q: Why not always use online adaptation?** On external CALCE it makes nominal coverage slightly higher but substantially widens intervals and can slightly worsen MAE on longer horizons.

**Q: Next experiment?** Acquire one or more EV fleets with timestamped BMS telemetry, vehicle IDs, verified repair/fault events, censored non-failures and cost-sensitive prospective evaluation.
