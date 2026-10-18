"""UDS long sensor streams -> backward-asof time-aligned table.

A preparation utility, not validated on original 622 MB TUM Parquet archive.
Supports field logs with columns time, value_id, value; no fault labels assumed.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

VALUE_MAP = {4:'vehicle_speed_kmh',900:'soc_pct',1200:'pack_voltage_v',
             1208:'pack_temp_min_c',1209:'pack_temp_max_c',1295:'cell_voltage_delta_v',
             1288:'cell_c_rate_per_h'}


def align_tum_events(events: pd.DataFrame,vehicle_id:str, interval='10s', max_age='20s',
                     max_rows=60480) -> pd.DataFrame:
    """As-of joins use past sensor values only, with a strict freshness bound.

    No forward filling across long gaps; missing values remain missing. Date
    range and max_rows must be constrained when using multi-year sensor logs.
    """
    for field in ['time','value_id','value']:
        if field not in events.columns:raise ValueError(f'Missing TUM event field: {field}')
    e=events[['time','value_id','value']].copy()
    if pd.api.types.is_numeric_dtype(e['time']):
        raise ValueError('Numeric timestamps need explicit source-unit conversion before alignment')
    e['timestamp']=pd.to_datetime(e['time'],errors='coerce',utc=True)
    if e.timestamp.isna().any():raise ValueError('Invalid TUM timestamps')
    e['value_id']=pd.to_numeric(e['value_id'],errors='coerce')
    e['value']=pd.to_numeric(e['value'],errors='coerce')
    e=e.dropna(subset=['value_id','value'])
    e=e[e.value_id.isin(VALUE_MAP)]
    if e.empty:raise ValueError('No supported TUM value_ids found')
    start=e.timestamp.min().floor(interval)
    end=e.timestamp.max().ceil(interval)
    t=pd.date_range(start,end,freq=interval,tz='UTC')
    if len(t)>max_rows:raise ValueError(f'Range has {len(t)} rows; narrow the time window before alignment (limit {max_rows})')
    wide=pd.DataFrame({'timestamp':t})
    for sid,name in VALUE_MAP.items():
        signal=e[e.value_id==sid][['timestamp','value']].sort_values('timestamp').drop_duplicates('timestamp',keep='last')
        if signal.empty:
            wide[name]=np.nan
            continue
        match=pd.merge_asof(wide[['timestamp']],signal,on='timestamp',direction='backward',tolerance=pd.Timedelta(max_age))
        wide[name]=match['value'].to_numpy()
    wide['vehicle_id']=vehicle_id
    important=['pack_voltage_v','soc_pct','vehicle_speed_kmh']
    wide['usable_core_signals']=wide[important].notna().all(axis=1)
    # A high-level data quality screen; not an EV safety or sensor plausibility test.
    wide['invalid_basic_range']=(~wide.soc_pct.between(0,100)&wide.soc_pct.notna())|(wide.vehicle_speed_kmh.lt(0)&wide.vehicle_speed_kmh.notna())
    return wide
