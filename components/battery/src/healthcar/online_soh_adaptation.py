"""Iteration 16: delayed-label prequential SOH interval adaptation.

This is a retrospective online REPLAY of existing leave-one-cell-out NASA lab forecasts.
For a forecast created at cycle t, a residual from an earlier forecast is usable
ONLY if its target_cycle <= t; no test-cell future outcome enters the forecast.

Policies are exploratory, not hyperparameter-selected on independent validation:
source_fixed, online_bias, expanding_radius, bias_and_radius.
All predictive intervals are empirical with NO formal coverage guarantees for
serially correlated or distribution-shifted laboratory cells.
"""
from __future__ import annotations
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

POLICIES = ("source_fixed", "online_bias", "expanding_radius", "bias_and_radius")
LAB_NOTICE = "NASA lab 18650 capacity, NOT a vehicle-pack failure probability or maintenance decision"


def conservative_quantile(values, alpha=0.10):
    """Finite-sample order statistic; returns inf if n too small."""
    a = np.sort(np.asarray(values, dtype=float))
    if not (0 < alpha < 1):
        raise ValueError("alpha must be between 0 and 1")
    if not len(a) or not np.isfinite(a).all() or np.any(a < 0):
        raise ValueError("Expected finite, nonnegative errors")
    k = math.ceil((len(a) + 1) * (1 - alpha))
    return float(a[k - 1]) if k <= len(a) else float("inf")


def run_prequential(frame: pd.DataFrame, *, history_window=30, min_history=20, alpha=0.10):
    """Replay a frozen outer-fold model using only *matured* past errors.

    Returns one record per original forecast per policy. The input's 'true_soh_pct'
    must be a simulated outcome stream; it may be consulted only after target_cycle.
    Individual original model predictions/calibration widths are held constant.
    """
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0,1)")
    if not (isinstance(history_window, int) and isinstance(min_history, int)
            and 12 <= min_history <= history_window):
        raise ValueError("min_history >= 12 and history_window >= min_history required")
    expected = {"horizon", "heldout_cell", "origin_cycle", "target_cycle",
                "true_soh_pct", "selected_pred_soh_pct", "model_lower_pct", "model_upper_pct", "selected_model"}
    if not expected.issubset(frame.columns):
        raise ValueError("Missing prequential source fields: " + str(sorted(expected-set(frame.columns))))
    if frame.duplicated(["heldout_cell", "horizon", "origin_cycle"]).any():
        raise ValueError("Duplicate prediction origin")
    original = frame.copy()
    numeric = ["horizon", "origin_cycle", "target_cycle", "true_soh_pct",
               "selected_pred_soh_pct", "model_lower_pct", "model_upper_pct"]
    if not np.isfinite(original[numeric].to_numpy(dtype=float)).all():
        raise ValueError("Non-finite forecast data")
    if (original.horizon.le(0) | original.origin_cycle.ge(original.target_cycle)).any():
        raise ValueError("Invalid prediction horizon")
    if not (original.target_cycle-original.origin_cycle == original.horizon).all():
        raise ValueError("target_cycle must equal origin_cycle plus horizon")
    if ((original.model_upper_pct-original.model_lower_pct).le(0)).any():
        raise ValueError("Expected positive source-calibrated radius")
    if not np.allclose(original.model_lower_pct+original.model_upper_pct,
                       2*original.selected_pred_soh_pct, atol=1e-7):
        raise ValueError("Source interval is not centered on source prediction")

    rows = []
    for (horizon, cell), group in original.groupby(["horizon", "heldout_cell"], sort=True):
        # Each policy has its own, previously issued prequential errors. They are
        # appended at creation, but ONLY eligible when the *target* has matured.
        issued = {policy: [] for policy in POLICIES}
        raw_issued = []
        g = group.sort_values("origin_cycle")
        for observation in g.itertuples(index=False):
            origin, target = int(observation.origin_cycle), int(observation.target_cycle)
            base = float(observation.selected_pred_soh_pct)
            truth = float(observation.true_soh_pct)
            source_radius = (float(observation.model_upper_pct)-float(observation.model_lower_pct))/2
            past_raw = [item for item in raw_issued if item[0] <= origin][-history_window:]
            bias = float(np.median([e for _,e in past_raw])) if len(past_raw) >= min_history else 0.0
            for policy in POLICIES:
                prior = [item for item in issued[policy] if item[0] <= origin][-history_window:]
                ready = len(prior) >= min_history
                adaptive_bias = policy in ("online_bias", "bias_and_radius") and ready
                adaptive_radius = policy in ("expanding_radius", "bias_and_radius") and ready
                center = base + bias if adaptive_bias else base
                online_q = conservative_quantile([e for _,e in prior], alpha=alpha) if adaptive_radius else float("nan")
                radius = max(source_radius, online_q) if adaptive_radius else source_radius
                residual = truth-center  # stored, but NOT usable until target matures
                eligible_last_target = max((x[0] for x in prior), default=None)
                rows.append({
                    "horizon": int(horizon), "heldout_cell": str(cell), "origin_cycle": origin,
                    "target_cycle": target, "policy": policy, "selected_model": observation.selected_model,
                    "true_soh_pct": truth, "forecast_soh_pct": center,
                    "raw_forecast_soh_pct": base, "source_radius_pp": source_radius,
                    "online_radius_pp": online_q, "used_radius_pp": radius,
                    "bias_correction_pp": bias if adaptive_bias else 0.0,
                    "matured_count": len(prior), "latest_matured_target_cycle": eligible_last_target,
                    "adapted": bool(ready and (adaptive_radius or adaptive_bias)),
                    "lower_pct": center-radius, "upper_pct": center+radius,
                    "covers": bool(abs(residual) <= radius+1e-10),
                    "abs_error_pp": abs(residual), "width_pp": 2*radius,
                    "data_provenance": LAB_NOTICE,
                })
                issued[policy].append((target, abs(residual)))
            raw_issued.append((target, truth-base))
    ans = pd.DataFrame(rows)
    assert (ans.latest_matured_target_cycle.dropna() <= ans.loc[ans.latest_matured_target_cycle.notna(), "origin_cycle"]).all()
    return ans


def summarize_replay(prequential: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    policy = (prequential.groupby(["horizon", "policy"],sort=True)
          .agg(n=("covers", "size"), coverage=("covers", "mean"), mae_pp=("abs_error_pp", "mean"),
               interval_width_pp=("width_pp", "mean"), adapted_n=("adapted", "sum"))
          .reset_index())
    assets = (prequential.groupby(["horizon", "heldout_cell", "policy"],sort=True)
          .agg(n=("covers", "size"), coverage=("covers", "mean"), mae_pp=("abs_error_pp", "mean"),
               interval_width_pp=("width_pp", "mean"), adapted_n=("adapted", "sum"))
          .reset_index())
    return policy,assets


def evaluate_replay(input_csv, output_dir, history_window=30, min_history=20, alpha=.1):
    src=Path(input_csv)
    if not src.is_file():
        raise FileNotFoundError("Run scripts/run_iteration15_cross_cell.py first")
    observations=pd.read_csv(src)
    pp=run_prequential(observations,history_window=history_window,min_history=min_history,alpha=alpha)
    policy,asset=summarize_replay(pp)
    out=Path(output_dir);out.mkdir(parents=True, exist_ok=True)
    pp.to_csv(out/"prequential_predictions.csv", index=False)
    policy.to_csv(out/"policy_summary.csv", index=False)
    asset.to_csv(out/"per_cell_comparison.csv", index=False)
    meta={"project":"HealthCar | Iteration 16 prequential SOH interval adaptation",
      "dataset":"NASA PCoE 18650 lab capacities, four cells from Iteration 15",
      "source_predictions":str(src),"n_original_predictions":len(observations),
      "n_prequential_rows":len(pp),"policies":list(POLICIES),
      "history_window":history_window,"min_matured_history":min_history,"alpha":alpha,
      "time_rule":"At origin t, only prior forecasts with target_cycle <= t are eligible for updates",
      "intervals":"Empirical, no distribution-free guarantee with dependent or shifted cells",
      "selection_caveat":"Retrospective policy comparison on same four cells. NOT a newly validated prospective policy.",
      "lab_not_ev":True,"failure_labels":False,"automatic_maintenance_decisions":False,
      "model_updated":False,"update_mechanism":"Prediction bias and uncertainty only; source fitted estimators are frozen"}
    (out/"protocol.json").write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding="utf8")
    return {"replay":pp,"summary":policy,"per_cell":asset,"protocol":meta}
