"""Reproducibility guard for original CUPRA ambient source-time float64 jitter."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from read_pinned_thermal_grid import original_source_timestamp


def test_original_float64_ambient_clock_restores_millisecond_measurement():
    recorded=pd.Timestamp('2022-11-21T08:43:23.023000')
    # The SHA-pinned source's ambient epoch-nanosecond double cannot exactly
    # represent its nominal 1 ms timestamp and introduces ~64 ns residue.
    decoded=pd.Series([np.float64(recorded.value)])
    uncorrected=pd.to_datetime(decoded,unit='ns').iloc[0]
    assert uncorrected != recorded
    corrected=original_source_timestamp('ambient_source_time', decoded).iloc[0]
    assert corrected==recorded
    now=pd.Timestamp('2022-11-21T08:43:30')
    assert (now-corrected).total_seconds()==6.977


def test_source_clock_restoration_preserves_null_and_monotonicity():
    stamps=[pd.Timestamp('2022-11-21T08:43:23.023'),
            pd.Timestamp('2022-11-21T08:43:33.031'),
            pd.Timestamp('2022-11-21T08:43:43.037')]
    values=pd.Series([float(x.value) for x in stamps]+[np.nan])
    out=original_source_timestamp('ambient_source_time',values)
    assert list(out.iloc[:3])==stamps
    assert pd.isna(out.iloc[-1])
    assert out.iloc[:3].is_monotonic_increasing


def test_other_source_and_grid_clock_columns_are_not_modified():
    time=pd.Timestamp('2022-11-21T08:43:23.023000')
    encoded=pd.Series([float(time.value)])
    plain=pd.to_datetime(encoded,unit='ns')
    assert original_source_timestamp('temp_source_time',encoded).equals(plain)
    assert original_source_timestamp('time',encoded).equals(plain)


def test_ambient_source_time_precision_no_more_than_half_microsecond():
    ns=[pd.Timestamp('2022-11-21T08:43:23.023').value,
        pd.Timestamp('2022-11-21T08:43:23.023400').value]
    encoded=pd.Series([float(x) for x in ns])
    before=pd.to_datetime(encoded,unit='ns')
    after=original_source_timestamp('ambient_source_time',encoded)
    delta=(after-before).abs()
    assert all(x<=pd.Timedelta(microseconds=0.5) for x in delta)
