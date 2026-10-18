"""SCUT real-world EV CSV converter with explicit provenance and quality guards.

No source archive is bundled. ZIP support accepts CSV (not unsafe arbitrary extraction).
This does NOT provide verified fault labels, calibrated risks or model deployment.
"""
from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd

FIELDS = {
    'Time': 'timestamp',
    'vhc_speed': 'vehicle_speed_kmh',
    'charging_signal': 'charging_signal',
    'vhc_totalMile': 'odometer_km',
    'hv_voltage': 'pack_voltage_v',
    'hv_current': 'pack_current_a',
    'bcell_soc': 'soc_pct',
    'bcell_maxVoltage': 'cell_voltage_max_v',
    'bcell_minVoltage': 'cell_voltage_min_v',
    'bcell_maxTemp': 'pack_temp_max_c',
    'bcell_minTemp': 'pack_temp_min_c',
}
REQUIRED = {'Time', 'vhc_speed', 'hv_voltage', 'bcell_soc'}


def available_files(zip_path: Path) -> list[dict]:
    """Return member names/sizes without extracting or executing archive contents."""
    with ZipFile(zip_path) as z:
        return [{'name': e.filename, 'uncompressed_bytes': e.file_size,
                 'is_csv': e.filename.lower().endswith(('.csv', '.txt'))}
                for e in z.infolist() if not e.is_dir()]


def _read_csv(source, max_input_rows: int, encoding: str) -> pd.DataFrame:
    # Restrict row count to make a bounded research pilot feasible on a laptop.
    df = pd.read_csv(source, nrows=max_input_rows, encoding=encoding, low_memory=False)
    df.columns = [str(c).strip().lstrip('\ufeff') for c in df.columns]
    return df


def read_source(path: Path, max_input_rows: int = 100_000,
                member: str | None = None, encoding: str = 'utf-8-sig') -> tuple[pd.DataFrame, str]:
    """Load bounded CSV data from plain CSV or a named CSV member inside ZIP.

    In multi-CSV archives `--member` is mandatory. Never blindly concatenate
    different vehicles/sections. No arbitrary archive extraction is performed.
    """
    path = Path(path)
    if max_input_rows < 100:
        raise ValueError('max_input_rows must be at least 100')
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.suffix.lower() != '.zip':
        if member is not None:
            raise ValueError('--member only applies to ZIP')
        if path.suffix.lower() not in {'.csv', '.txt'}:
            raise ValueError('Expected CSV or ZIP containing CSV')
        return _read_csv(path, max_input_rows, encoding), str(path)
    with ZipFile(path) as z:
        candidates = [i.filename for i in z.infolist()
                      if not i.is_dir() and i.filename.lower().endswith('.csv')]
        if member is None:
            if len(candidates) != 1:
                raise ValueError(f'ZIP contains {len(candidates)} CSV files. Choose --member from: {candidates[:30]}')
            member = candidates[0]
        if member not in candidates:
            raise ValueError(f'CSV member not found: {member}; candidates: {candidates[:30]}')
        with z.open(member) as f:
            frame = _read_csv(f, max_input_rows, encoding)
    return frame, f'{path}::{member}'


def _parse_timestamp(series: pd.Series, timezone: str) -> pd.Series:
    # The SCUT README specifies timestamps but does not document timezone.
    # Caller supplies assumption. Never silently infer Unix seconds/milliseconds.
    if pd.api.types.is_numeric_dtype(series):
        raise ValueError('Numeric timestamps need a documented unit and explicit conversion')
    parsed = pd.to_datetime(series, errors='coerce', format='mixed')
    if parsed.isna().all():
        raise ValueError('No parseable timestamps; inspect the original Time format')
    if parsed.isna().any():
        raise ValueError(f'Unparseable Time values: {int(parsed.isna().sum())}')
    if isinstance(parsed.dtype, pd.DatetimeTZDtype):
        return parsed.dt.tz_convert('UTC')
    if pd.api.types.is_datetime64_any_dtype(parsed):
        try:
            return parsed.dt.tz_localize(timezone, ambiguous='raise', nonexistent='raise').dt.tz_convert('UTC')
        except Exception as exc:
            raise ValueError(f'Timezone localization failed ({timezone}): {exc}') from exc
    raise ValueError('Mixed timezone formats; normalize Time explicitly before importing')


def prepare_scut_frame(source: pd.DataFrame, vehicle_id: str, *,
                       operation: str = 'driving', timezone: str = 'UTC',
                       sample_interval: str = '10s') -> tuple[pd.DataFrame, dict]:
    """Convert SCUT operating records to the schema of `score_field_anomalies`.

    For original 0.1 Hz data, do not resample by interpolation. Optional 10-s
    bin reduction uses LAST observation inside each bin, so each output row
    represents measurements observed by the end of the bin (never future fill).
    """
    source = source.copy()
    source.columns = [str(c).strip().lstrip('\ufeff') for c in source.columns]
    missing = REQUIRED - set(source.columns)
    if missing:
        raise ValueError(f'SCUT source missing necessary fields: {sorted(missing)}; seen={list(source.columns)[:20]}')
    if operation not in {'driving', 'charging', 'all'}:
        raise ValueError('operation must be driving, charging or all')
    total_records = len(source)
    if 'charging_signal' not in source and operation != 'all':
        raise ValueError('Cannot verify driving/charging without charging_signal: use --operation all if intentional')
    source = source.rename(columns=FIELDS)
    source['timestamp'] = _parse_timestamp(source.timestamp, timezone)
    for col in FIELDS.values():
        if col != 'timestamp' and col in source:
            source[col] = pd.to_numeric(source[col], errors='coerce')
    if operation != 'all':
        source = source[source.charging_signal.eq(3 if operation=='driving' else 1)].copy()
    if source.empty:
        raise ValueError('No rows remain after operation filter')
    filtered_rows = len(source)
    n_unordered = int((source.timestamp.diff().dt.total_seconds().dropna()<0).sum())
    n_duplicates = int(source.timestamp.duplicated().sum())
    source = source.sort_values('timestamp', kind='mergesort').drop_duplicates('timestamp',keep='last')
    source = source.set_index('timestamp')
    # Rebin only if asked; we use bins ending at the labeled timestamp.
    if sample_interval != 'raw':
        source = source.resample(sample_interval, label='right', closed='right').last().dropna(how='all')
    source = source.reset_index()
    source['vehicle_id'] = vehicle_id
    for c in ['pack_temp_min_c','pack_temp_max_c','cell_voltage_max_v','cell_voltage_min_v']:
        if c not in source: source[c] = np.nan
    source['cell_voltage_delta_v'] = source.cell_voltage_max_v - source.cell_voltage_min_v
    # Validate source units before any scoring. No silent mV->V heuristic.
    vmax = source[['cell_voltage_min_v','cell_voltage_max_v']].max().max()
    if pd.notna(vmax) and vmax>10:
        raise ValueError(f'Unexpected maximum cell voltage {vmax}; verify source V versus mV before use')
    cols = ['timestamp','vehicle_id','vehicle_speed_kmh','soc_pct','pack_voltage_v',
            'pack_temp_min_c','pack_temp_max_c','cell_voltage_delta_v',
            'pack_current_a','odometer_km','charging_signal']
    for c in cols:
        if c not in source:source[c]=np.nan
    out = source[cols].copy()
    audit = {
        'data_kind':'REAL_CANDIDATE_UNVERIFIED_ORIGIN',
        'vehicle_id':vehicle_id,
        'source_rows_read':int(total_records),
        'after_state_filter_rows':int(filtered_rows),
        'output_rows':int(len(out)),
        'out_of_order_pairs_after_filter':n_unordered,
        'duplicate_timestamps_before_dedup':n_duplicates,
        'operation':operation,
        'time_zone_assumption':timezone,
        'sample_interval':sample_interval,
        'first_record_utc':out.timestamp.min().isoformat(),
        'last_record_utc':out.timestamp.max().isoformat(),
        'missing_core_rate':float(out[['vehicle_speed_kmh','soc_pct','pack_voltage_v']].isna().any(axis=1).mean()),
        'notice':'No verified fault labels or validated failure-risk calibration.'
    }
    return out,audit
