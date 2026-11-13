"""Synthetic causal-index and model-scoring tests (no original private ZIP)."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import verify_thermal_full_original_numeric_replay as check


def synthetic_source(n=40):
    rows=[]
    for i in range(n):
        now=pd.Timestamp('2022-11-21T08:43:20')+pd.Timedelta(seconds=10*i)
        rows.append({
            'asset_id':'CUP2','session_id':'CUP2_synthetic',
            'time':now,'temp':20+0.1*i,'stator':21.,
            'speed':22.,'ambient':17.,'aux':100.,
            'temp_source_time':now-pd.Timedelta(seconds=1),
        })
    return pd.DataFrame(rows)


def test_original_frozen_horizon_counts_remain_exact():
    # Synthetic overrides of expected counts must never change the real
    # archived reference inventory required for original source acceptance.
    assert check.EXPECTED_HORIZON_COUNTS == {
        10: 51709, 30: 46704, 60: 40227, 120: 30568
    }
    assert sum(check.EXPECTED_HORIZON_COUNTS.values()) == 169208


def test_history_features_and_horizon_eligibility_exclude_future_labels(monkeypatch):
    monkeypatch.setattr(check,'EXPECTED_HORIZON_COUNTS',
                        {10:36,30:34,60:31,120:25})
    grid=synthetic_source()
    result=check.eligible_source_rows(grid)
    assert len(result)==126
    assert {'truth','target_source_time','target_time','delta'}.isdisjoint(result.columns)
    assert set(check.FEATURES).issubset(result.columns)
    for h,n in ((10,36),(30,34),(60,31),(120,25)):
        group=result[result.horizon_s==h]
        assert len(group)==n
        assert group.time.iloc[0]==grid.time.iloc[3]
        assert group.time.max()==grid.time.iloc[-h//10-1]


def test_missing_future_temperature_prevents_label_eligible_replay(monkeypatch):
    grid=synthetic_source(40)
    grid.loc[15,'temp']=np.nan
    monkeypatch.setattr(check,'EXPECTED_HORIZON_COUNTS',
                        {10:1,30:1,60:1,120:1})
    with pytest.raises(check.FrozenSourceReplayError,match='eligibility count differs'):
        check.eligible_source_rows(grid)


def test_original_frozen_model_families_cannot_admit_invalid_predict():
    frame=pd.DataFrame([{key:1. for key in check.FEATURES}])
    assert check.frozen_predict({'name':'persistence'},frame,10).tolist()==[1.]
    assert check.frozen_predict({'name':'linear_trend_30s'},frame,30).tolist()==[31.]
    with pytest.raises(check.FrozenSourceReplayError,match='prediction interface'):
        check.frozen_predict({'name':'random_forest_delta','model':None},frame,120)
    with pytest.raises(check.FrozenSourceReplayError,match='model family'):
        check.frozen_predict({'name':'future_failure_probability'},frame,120)


def test_missing_or_modified_original_zip_fails_before_model_deserialization(tmp_path):
    bad=tmp_path/'unapproved.zip'
    bad.write_bytes(b'unapproved')
    with pytest.raises(check.FrozenSourceReplayError,match='immutable SHA'):
        check.replay(bad)
