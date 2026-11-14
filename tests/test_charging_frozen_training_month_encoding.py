"""Month phase reproducibility for HGB splits, anchored to frozen TRAIN only.

No test outcomes/features, source records, model weights or probability thresholds
are used for the calendar encoder.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "components/charging/scripts")]
from charging_runtime import (
    ChargingSessionRiskRuntime, SOURCES, NUM, CAT,
    frozen_training_month_encoding, protocol_hash,
)


def training_calendar():
    rows = []
    for month in range(1, 13):
        phase = 2 * np.pi * (month - 1) / 12
        sin = float(np.sin(phase))
        cos = float(np.cos(phase))
        if month == 8:
            sin = float(np.nextafter(sin, np.inf))
        for day in (4, 12):
            rows.append({
                "start": pd.Timestamp(year=2020, month=month, day=day),
                "role": "train", "month_sin": sin, "month_cos": cos
            })
    return pd.DataFrame(rows)


def make_runtime(encoding=None):
    return ChargingSessionRiskRuntime(
        SOURCES["session_source"]["posts"][0],
        dict(
            selected="causal_charger_history30", model=None, calibrator=None,
            train_prevalence=.1, threshold=.15, features=NUM+CAT, numeric=NUM,
            categorical=CAT, protocol_sha256=protocol_hash("session_risk_protocol.json"),
        ), training_month_encoding=encoding,
    )


def test_training_phase_stores_exact_original_binary_month_values():
    data = training_calendar()
    encoding = frozen_training_month_encoding(data)
    assert set(encoding) == set(range(1, 13))
    assert encoding[8][0] == data[data.start.dt.month.eq(8)].iloc[0].month_sin
    runtime = make_runtime(encoding)
    baseline = make_runtime()
    date = pd.Timestamp("2021-08-01T12:00:00")
    categories = {name:"synthetic" for name in CAT}
    pinned = runtime._features_at(date, categories)
    raw = baseline._features_at(date, categories)
    assert pinned["month_sin"] == encoding[8][0]
    assert pinned["month_cos"] == encoding[8][1]
    assert pinned["month_sin"] != raw["month_sin"]
    assert np.isclose(pinned["month_sin"], raw["month_sin"], atol=1e-12, rtol=0)


def test_test_rows_or_labels_never_feed_training_calendar():
    training = training_calendar()
    calendar = frozen_training_month_encoding(training)
    injected = pd.DataFrame([{
        "start": pd.Timestamp("2021-08-02T12:00:00"),
        "role": "test",
        "month_sin": 0.999,
        "month_cos": 0.999,
        "target30": 1,
        "probability": 0.999
    }])
    pd.concat([training, injected], ignore_index=True)
    combined = pd.concat([training, injected], ignore_index=True)
    assert frozen_training_month_encoding(combined) == calendar


def test_all_twelve_training_months_required():
    data = training_calendar()
    with pytest.raises(ValueError, match="Missing training calendar"):
        frozen_training_month_encoding(data[data.start.dt.month.ne(2)])


def test_inconsistent_training_encoding_rejected():
    data = training_calendar()
    data.loc[(data.start.dt.month.eq(8)) & (data.start.dt.day.eq(12)), "month_sin"] += 1e-13
    with pytest.raises(ValueError, match="Inconsistent"):
        frozen_training_month_encoding(data)


def test_wildly_wrong_or_nonfinite_training_sine_rejected():
    data = training_calendar()
    data.loc[data.start.dt.month.eq(8), "month_sin"] = 0.5
    with pytest.raises(ValueError, match="incompatible"):
        frozen_training_month_encoding(data)
    data = training_calendar()
    data.loc[data.start.dt.month.eq(8), "month_sin"] = float("nan")
    with pytest.raises(ValueError):
        frozen_training_month_encoding(data)


def test_training_boundaries_or_invalid_table_rejected():
    data = training_calendar()
    data.loc[data.start.dt.month.eq(8), "start"] = pd.Timestamp("2022-08-01")
    with pytest.raises(ValueError, match="training timestamps only"):
        frozen_training_month_encoding(data)
    with pytest.raises(ValueError, match="Invalid frozen training month encoding"):
        make_runtime({1: (0.0, 1.0)})


def test_replay_uses_training_table_in_both_batch_and_single_check():
    code = (ROOT / "scripts/verify_charging_saved_replay.py").read_text(encoding="utf-8")
    assert "month_encoding = frozen_training_month_encoding(features)" in code
    assert code.count("training_month_encoding=month_encoding") == 2
    assert "reference" in code
