"""HealthCar Iteration 12 — cross-trip EV multi-sensor screening on real BMW i3 data.

Research only; no fault labels, no real-world safety thresholds or failure-probability claims.
The bundled .pack36 files are 5-second averages quantized from real 10 Hz BMW i3 CSVs.
Original samples: https://github.com/HardikJain98/Temperature-Prediction-in-EVs
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
PACK_DIR = ROOT / "data" / "derived" / "bmw_i3"
OUT = ROOT / "results" / "iteration12" / "REAL_BMW_I3_MULTITRIP"
SOURCE = "https://github.com/HardikJain98/Temperature-Prediction-in-EVs"
PROVENANCE = {
    "TripA03": {"source_rows": 6706, "n_windows": 135, "fnv32": 3674602244, "sha": "f437ea8302876b75bedabd867892f15a5d779a24"},
    "TripA04": {"source_rows": 4124, "n_windows": 83, "fnv32": 1218005996, "sha": "9792bf140ab772686d9e156b3d975ee3b754c623"},
    "TripA14": {"source_rows": 6946, "n_windows": 139, "fnv32": 3164740235, "sha": "490a642805d4705401c302ce4b74dc072feae00e"},
    "TripA17": {"source_rows": 6687, "n_windows": 134, "fnv32": 2536431924, "sha": "87940268b5d8827ca9020e1210e569ea81c7f9b2"},
}
RAW_FEATURES = ["speed_kmh", "voltage_v", "current_a", "battery_temp_c", "soc_pct", "accel_mps2"]
SCALES = np.array([10, 10, 10, 10, 10, 100])
# No current as regressor feature: it is used to construct the outcome.
X_FEATURES = ["speed_kmh", "accel_mps2", "voltage_v", "soc_pct", "battery_temp_c"]
IF_FEATURES = ["speed_kmh", "accel_mps2", "voltage_v", "current_a", "soc_pct", "battery_temp_c"]


def decode_pack(path: Path) -> pd.DataFrame:
    name = path.stem
    if name not in PROVENANCE:
        raise ValueError(f"Unknown source: {name}")
    encoded = path.read_text(encoding="utf-8").strip().split(";")
    vals = np.zeros(6, dtype=np.int64)
    decoded = []
    checksum = 2166136261
    for i, row in enumerate(encoded):
        units = row.split(".")
        if len(units) != 6:
            raise ValueError(f"{name} invalid encoded row {i}")
        for j, token in enumerate(units):
            vals[j] += int(token, 36)
            checksum = ((checksum ^ (int(vals[j]) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
        decoded.append(vals.copy())
    expected = PROVENANCE[name]
    if len(decoded) != expected["n_windows"] or checksum != expected["fnv32"]:
        raise ValueError(f"Data corruption in {name}: rows={len(decoded)}, checksum={checksum}")
    df = pd.DataFrame(np.asarray(decoded, dtype=float) / SCALES, columns=RAW_FEATURES)
    df.insert(0, "time_s", np.arange(len(df)) * 5.0)
    df.insert(0, "trip_id", name)
    df["power_kw"] = -df["voltage_v"] * df["current_a"] / 1000.0
    df["mode"] = np.select(
        [df["speed_kmh"] < 2, df["accel_mps2"] > 0.2, df["accel_mps2"] < -0.2],
        ["stationary", "accelerating", "decelerating"],
        default="steady",
    )
    return df


def load_real_data() -> pd.DataFrame:
    df = pd.concat([decode_pack(PACK_DIR / f"{name}.pack36") for name in PROVENANCE], ignore_index=True)
    validate(df)
    return df


def validate(df: pd.DataFrame) -> None:
    if df[RAW_FEATURES + ["power_kw"]].isna().any().any():
        raise ValueError("Missing values")
    if not (df["speed_kmh"].between(-0.5, 200) & df["voltage_v"].between(200, 500) & df["soc_pct"].between(0, 100) & df["battery_temp_c"].between(-30, 65)).all():
        raise ValueError("Values outside diagnostic research plausibility bands")
    if not all(g["time_s"].is_monotonic_increasing and not g["time_s"].duplicated().any() for _, g in df.groupby("trip_id")):
        raise ValueError("Invalid timestamps")


def split_tripwise(df: pd.DataFrame, heldout: str) -> tuple[pd.DataFrame,pd.DataFrame,pd.DataFrame]:
    # Every fold: first 70% of OTHER trips train; last 30% calibrate, chronological per trip.
    train, calib = [], []
    for trip, g in df.groupby("trip_id", sort=True):
        if trip == heldout:
            continue
        n = int(len(g) * .70)
        train.append(g.iloc[:n])
        calib.append(g.iloc[n:])
    tr = pd.concat(train).copy()
    ca = pd.concat(calib).copy()
    te = df.loc[df.trip_id.eq(heldout)].copy()
    assert not set(tr.index) & set(ca.index)
    assert not set(tr.index) & set(te.index)
    assert not set(ca.index) & set(te.index)
    return tr, ca, te


def fit_models(train: pd.DataFrame):
    x = train[X_FEATURES]
    y = train["power_kw"]
    models = {
        "Training median": None,
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
        "Random Forest": RandomForestRegressor(n_estimators=120, min_samples_leaf=4, max_features=0.8, random_state=42, n_jobs=1),
    }
    for model in models.values():
        if model is not None: model.fit(x, y)
    return models


def predict(model, data: pd.DataFrame, train: pd.DataFrame) -> np.ndarray:
    if model is None:
        return np.full(len(data), np.median(train["power_kw"]))
    return model.predict(data[X_FEATURES])


def episode_count(flags: np.ndarray) -> int:
    return int(np.sum(flags & ~np.r_[False, flags[:-1]]))


def rolling_shift_guard(flags: np.ndarray, window: int = 12, required: int = 9) -> np.ndarray:
    """Research policy: distinguish persistent model mismatch from individual outliers.

    Uses only the current and preceding observations. Not a confirmed fault detector.
    """
    if window < 2 or not 1 <= required <= window:
        raise ValueError("Invalid window or required count")
    a = np.asarray(flags, dtype=bool)
    out = np.zeros(len(a), dtype=bool)
    for i in range(window - 1, len(a)):
        out[i] = np.count_nonzero(a[i-window+1:i+1]) >= required
    return out


def one_fold(df: pd.DataFrame, test_trip: str):
    train, cal, test = split_tripwise(df, test_trip)
    models = fit_models(train)
    # Model selection from calibration portion ONLY.
    c_mae = {name:float(mean_absolute_error(cal["power_kw"], predict(m, cal, train))) for name,m in models.items()}
    # Median is mandatory baseline, not eligible for selection.
    selected = min(["Ridge","Random Forest"], key=lambda k:(c_mae[k],k))
    ml = models[selected]
    p_cal = predict(ml, cal, train)
    p_test = predict(ml, test, train)
    # 97.5%-quantile calibration threshold (not a fault/safety threshold).
    q_resid = float(np.quantile(np.abs(cal["power_kw"].to_numpy()-p_cal), .975))
    # Independent unsupervised sensor novelty; same train-only fit + calibration.
    scaler = StandardScaler().fit(train[IF_FEATURES])
    detector = IsolationForest(n_estimators=140, contamination="auto", random_state=42, n_jobs=1)
    detector.fit(scaler.transform(train[IF_FEATURES]))
    c_if = -detector.score_samples(scaler.transform(cal[IF_FEATURES]))
    t_if = -detector.score_samples(scaler.transform(test[IF_FEATURES]))
    q_if = float(np.quantile(c_if, .975))
    residuals = np.abs(test["power_kw"].to_numpy()-p_test)
    residual_flag = residuals > q_resid
    novelty_flag = t_if > q_if
    flagged = residual_flag | novelty_flag
    shift_guard = rolling_shift_guard(flagged)
    # Human review only; group consecutive suspicious windows.
    details = test[["trip_id","time_s","speed_kmh","voltage_v","current_a","soc_pct","battery_temp_c","power_kw","mode"]].copy()
    details["predicted_power_kw"] = p_test
    details["abs_residual_kw"] = residuals
    details["residual_flag"] = residual_flag
    details["novelty_flag"] = novelty_flag
    details["review_flag"] = flagged
    details["model_shift_guard"] = shift_guard
    details["holdout_trip"] = test_trip
    detail_metrics = []
    for name, model in models.items():
        p = predict(model,test,train)
        detail_metrics.append({"test_trip":test_trip,"model":name,"calibration_mae_kw":c_mae[name],"test_mae_kw":float(mean_absolute_error(test["power_kw"],p)),"selected":name==selected})
    metrics = {"test_trip":test_trip,"train_n":len(train),"calibration_n":len(cal),"test_n":len(test),"selected_model":selected,"test_mae_kw":float(mean_absolute_error(test["power_kw"],p_test)),"baseline_test_mae_kw":float(mean_absolute_error(test["power_kw"],predict(None,test,train))),"residual_calib_threshold_kw":q_resid,"novelty_calib_threshold":q_if,"residual_flags":int(residual_flag.sum()),"novelty_flags":int(novelty_flag.sum()),"review_flags":int(flagged.sum()),"review_episodes":episode_count(flagged),"shift_guard_windows":int(shift_guard.sum()),"shift_guard_episodes":episode_count(shift_guard)}
    return metrics, detail_metrics, details


def plot_results(df, windows, fold_df):
    fig, axes = plt.subplots(2,2,figsize=(12,7),sharex=False)
    for ax, name in zip(axes.ravel(),PROVENANCE):
        d = windows.loc[windows.holdout_trip.eq(name)]
        ax.plot(d.time_s / 60, d.power_kw, label="Observed power",lw=1.5)
        ax.plot(d.time_s / 60, d.predicted_power_kw, label="Expected power",lw=1.2,alpha=.8)
        f=d.loc[d.review_flag]
        ax.scatter(f.time_s / 60, f.power_kw, color="darkred",marker="x",s=22,label="Review",zorder=3)
        ax.set_title(f"{name} — held-out MAE {float(fold_df.set_index('test_trip').loc[name,'test_mae_kw']):.2f} kW")
        ax.set_xlabel("Elapsed minutes");ax.set_ylabel("Pack discharge power (kW)");ax.grid(alpha=.2)
    axes[0,0].legend(ncol=3,loc="upper right",fontsize=7)
    fig.suptitle("HealthCar · Cross-trip BMW i3 real telemetry screening (5 s aggregated)",fontsize=13)
    fig.tight_layout()
    fig.savefig(OUT/"bmw_i3_cross_trip_research.png",dpi=160)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    df = load_real_data()
    df.to_csv(OUT/"bmw_i3_real_5s_aggregates.csv",index=False)
    ms=[]; cs=[]; windows=[]
    for trip in PROVENANCE:
        m, c, w = one_fold(df, trip)
        ms.append(m);cs.extend(c);windows.append(w)
    mdf = pd.DataFrame(ms)
    cdf = pd.DataFrame(cs)
    wdf = pd.concat(windows,ignore_index=True)
    mdf.to_csv(OUT/"cross_trip_metrics.csv",index=False)
    cdf.to_csv(OUT/"model_comparison.csv",index=False)
    wdf.to_csv(OUT/"heldout_screening.csv",index=False)
    plot_results(df,wdf,mdf)
    report={
       "status":"real_ev_multichannel_trip_holdout_screening_not_fault_validation",
       "source_url":SOURCE,"original_rows_total":sum(p["source_rows"] for p in PROVENANCE.values()),
       "aggregated_windows_total":len(df),"window_seconds":5,"source_git_blob_provenance":PROVENANCE,
       "data_lineage":"quantized (0.1 km/h, 0.1 V, 0.1 A, 0.1 C, 0.1 pct SOC, 0.01 m/s2) 5 s means of real original 10 Hz recorded data",
       "fold_protocol":"leave one full trip out, remaining trips each first 70% train, later 30% calibration; selected model by calibration MAE only",
       "pooled_mae_kw":float(np.average(mdf.test_mae_kw,weights=mdf.test_n)),
       "pooled_baseline_mae_kw":float(np.average(mdf.baseline_test_mae_kw,weights=mdf.test_n)),
       "total_review_flags":int(mdf.review_flags.sum()),
       "total_review_episodes":int(mdf.review_episodes.sum()),
       "total_heldout_windows":int(mdf.test_n.sum()),
       "total_shift_guard_windows":int(mdf.shift_guard_windows.sum()),
       "folds":ms,
       "limitations":["Same vehicle BMW i3, limited four trips; cannot generalize to all EV models", "No labels for actual failures; precision, recall, false-alert rate on faults are unavailable", "No SOH target per trip; do not infer battery life or failure probabilities", "Model-shift guard is a research heuristic (9 of past 12 flagged), not a safety-certified rule", "Battery current is signed (positive = charging); discharge power defined as minus V*I", "5-second averaging may conceal short-lived anomalies", "Sampled data are derived/rounded; full original CSV not bundled. Reproduction of aggregates verifies source checksums."],
    }
    (OUT/"research_summary.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Source raw records:",report["original_rows_total"],"5-s records:",len(df))
    print(mdf.to_string(index=False,float_format=lambda v:f"{v:.3f}"))
    print("Pooled MAE:",round(report["pooled_mae_kw"],3),"kW", "Pooled baseline MAE:",round(report["pooled_baseline_mae_kw"],3),"kW")
    print("Review flags:",report["total_review_flags"],"episodes:",report["total_review_episodes"],"persistent-shift guard windows:",report["total_shift_guard_windows"])
    return report


if __name__ == "__main__":
    main()
