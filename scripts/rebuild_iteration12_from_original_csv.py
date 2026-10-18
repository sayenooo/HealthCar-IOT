"""Rebuild verified 5-second BMW i3 aggregates from ORIGINAL public CSVs.

The files are not shipped in this archive: obtain TripA03.csv, TripA04.csv,
TripA14.csv and TripA17.csv from HardikJain98/Temperature-Prediction-in-EVs.
Original dataset attribution should be maintained (Battery and Heating Data in
Real Driving Cycles, BMW i3 real driving telemetry).
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_iteration12_bmw_multichannel import PROVENANCE, RAW_FEATURES, SCALES

COLUMNS = [
 "Velocity [km/h]", "Battery Voltage [V]", "Battery Current [A]",
 "Battery Temperature [°C]", "SoC [%]", "Longitudinal Acceleration [m/s^2]"
]


def original_to_rounded(raw: pd.DataFrame) -> np.ndarray:
    cols = ["Time [s]"] + COLUMNS
    if not set(cols).issubset(raw.columns):
        raise ValueError(f"Missing columns: {sorted(set(cols)-set(raw.columns))}")
    raw = raw.loc[:,cols].apply(pd.to_numeric,errors='raise')
    if raw.isna().any().any():raise ValueError('Missing values in original records')
    times=raw["Time [s]"].to_numpy()
    if (np.diff(times)<0).any() or (times<0).any():raise ValueError('Unordered or invalid times')
    keys = np.floor((times+1e-6)/5).astype(int)
    agg = raw.assign(time_bin=keys).groupby('time_bin',sort=True)[COLUMNS].mean()
    if (agg.index.to_numpy()!=np.arange(len(agg))).any():raise ValueError('Missing windows in this sample')
    # Match Javascript Math.round used in initial independent source extraction.
    return np.floor(agg.to_numpy()*SCALES + 0.5).astype(np.int64)


def checksum(values:np.ndarray)->int:
    s=2166136261
    for n in values.ravel(order='C'):
        s=((s^(int(n)&0xffffffff))*16777619)&0xffffffff
    return s


def main():
    pa=argparse.ArgumentParser()
    pa.add_argument('original_csv_directory',type=Path)
    args=pa.parse_args()
    for name, p in PROVENANCE.items():
        original=args.original_csv_directory/f'{name}.csv'
        if not original.exists():raise FileNotFoundError(original)
        df=pd.read_csv(original,sep=';',encoding='utf-8-sig')
        if len(df)!=p['source_rows']:raise ValueError(f'{name}: wrong original row count')
        vals=original_to_rounded(df)
        if len(vals)!=p['n_windows'] or checksum(vals)!=p['fnv32']:
            raise ValueError(f'{name}: source/version differs from verified data')
        print(f'{name}: verified {len(df)} raw records -> {len(vals)} five-second windows; checksum {checksum(vals)}')

if __name__=='__main__':main()
