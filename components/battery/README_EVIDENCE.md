# Battery research — GitHub evidence and reproduction

This guide describes the **initial 19 October study**. Current work is indexed in the [EV validation checkpoint](ev_validation/GITHUB_CHECKPOINT.md). The six laboratory modules are now shared from root `src/healthcar/`; their byte-identical component copies were removed on 1 November. Run the component from the full repository.

**Source:** HealthCar_Battery_Completed_Research_Package (19 October 2026). Research subplan C1–C6 completed *for selected measurable tasks*, not a complete automotive BMS or validated fault prediction system.

- **A · BMW i3 voltage monitoring:** 8 verified original trip CSVs (55,843 sensor rows), 555 complete ten-second windows; 547 scored windows; model selected without test-set retuning. Selected MAE **1.420 V**, electrical Ridge baseline **1.143 V**; 36 review windows, 23 episodes, 6 notices. Fault labels unavailable.
- **B · NASA laboratory SOH:** four independent lab cells; relative capacity forecasts at +1/+5/+10 cycles. Pooled selected-model MAEs **0.469 / 1.259 / 1.646 pp**. Simple mean-drift baseline is lower-error at +5/+10.
- **CALCE external laboratory check:** six lab cells; empirical interval coverage and widths, not field-pack failure risk. More adaptive coverage generally means wider intervals.
- **Replay & common contract:** 2,403 row-level outputs in the full supplied package; sources stay distinct. 43 automated checks passed in the packaged execution.

## Repository selection vs full archived source package

This GitHub addition intentionally includes original **Python research code, task cards, provenance, protocols, small results, NASA processed capacity and derived BMW windows**. It does **not** replicate third-party raw BMW/CALCE CSV files, multi-megabyte generated row-level replay tables, or trained model binaries. The original research package is preserved separately; the historical repository content is not deleted or rewritten.

To reproduce from the original upstream files:

```bash
cd components/battery
python -m pip install -r requirements.txt
python scripts/fetch_sources.py
python scripts/run_battery.py
```

The downloader verifies Git blob identities and **must stop** if upstream files change. An online connection to the original public datasets is required once, and independent source licensing must be respected. Do not assume every output from the full original archive can be read directly from this lean Git checkout without regenerating it.

## Do not overclaim

- A statistical voltage flag is **not** a confirmed BMW battery failure.
- NASA/CALCE cells are not the BMW battery pack; a laboratory SOH forecast is not an EV-pack SOH estimate.
- The chosen monitoring model did not outperform all simple baselines on held-out data.
- Historical splits / thresholds are preliminary research evidence, not proof of future fleet generalization.
- This is research CSV replay, **not a live car connection**.
