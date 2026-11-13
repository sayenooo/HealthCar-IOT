"""Original pinned Thermal clock must not vary with PyArrow installed.

These tests use mocked in-memory original-grid reader calls. They are
engineering regressions, not independent original EV validation.
"""
from pathlib import Path
import sys

import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'), str(ROOT/'scripts'),
             str(ROOT/'components/thermal/scripts')]
from verify_thermal_saved_replay import load_original_verified_grid


def source_grid(raw=True):
    t=pd.Timestamp('2022-11-21T08:43:23.023000')
    residue=t+pd.Timedelta(nanoseconds=64) if raw else t
    return pd.DataFrame({
        'time':[pd.Timestamp('2022-11-21T08:43:30')],
        'asset_id':['CUP2'], 'session_id':['CUP2_00000'],
        'ambient_source_time':[residue],
        'ambient_age_s':[6.977],
        'temp':[35.], 'stator':[40.],
    })


def test_pyarrow_path_restores_original_pinned_ambient_clock(monkeypatch,tmp_path):
    original=source_grid(True)
    import verify_thermal_saved_replay as module
    monkeypatch.setattr(module.pd,'read_parquet',lambda _:original.copy())
    result=load_original_verified_grid(tmp_path/'approved-original.parquet')
    assert result['ambient_source_time'].iloc[0]==pd.Timestamp('2022-11-21T08:43:23.023')
    assert result['ambient_age_s'].iloc[0]==6.977
    assert result['time'].iloc[0]==source_grid(False)['time'].iloc[0]


def test_sha_fallback_clock_idempotent_and_matches_pyarrow(monkeypatch,tmp_path):
    import verify_thermal_saved_replay as module
    import read_pinned_thermal_grid as decoder
    original=tmp_path/'approved-original.parquet'
    original.write_bytes(b'Synthetic file - original SHA check mocked in test only')
    monkeypatch.setattr(module.pd,'read_parquet',lambda _:source_grid(True).copy())
    pyarrow=load_original_verified_grid(original)
    def no_arrow(_):
        raise ImportError('Simulated missing pyarrow')
    monkeypatch.setattr(module.pd,'read_parquet',no_arrow)
    monkeypatch.setattr(decoder,'decode_pinned_grid',lambda _:source_grid(False))
    fallback=load_original_verified_grid(original)
    pd.testing.assert_frame_equal(pyarrow,fallback,check_exact=True)


def test_missing_ambient_clock_fails_closed(monkeypatch,tmp_path):
    import verify_thermal_saved_replay as module
    monkeypatch.setattr(module.pd,'read_parquet',
                        lambda _:source_grid(True).drop(columns='ambient_source_time'))
    with pytest.raises(ValueError,match='Missing original ambient sensor clock'):
        load_original_verified_grid(tmp_path/'approved-original.parquet')


def test_original_invalid_ambient_clock_remains_missing(monkeypatch,tmp_path):
    import verify_thermal_saved_replay as module
    fake=source_grid(True)
    fake['ambient_source_time']=pd.NaT
    monkeypatch.setattr(module.pd,'read_parquet',lambda _:fake.copy())
    result=load_original_verified_grid(tmp_path/'approved-original.parquet')
    assert pd.isna(result['ambient_source_time'].iloc[0])
