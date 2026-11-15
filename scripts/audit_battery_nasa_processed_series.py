"""Read-only NASA processed capacity-series integrity; NOT EV-pack validation."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

CELLS = ('B0005', 'B0006', 'B0007', 'B0018')
SOURCE = 'NASA_PCoE_secondary_extraction'
CONTEXT = 'lab_18650_cell'
# Exact checked-in processed CSV bytes, not the upstream secondary-source hash.
PROCESSED_SHA256 = '13f8428ec929e6a1f70b5ee4bcbf54fc15baaa4151314b05ea2a7afe609574b1'
COLUMNS = ['battery_id', 'discharge_index', 'capacity_ah', 'source', 'measurement_context']

class SeriesError(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise SeriesError(reason)

def audit(csv_path: Path, *, expected_sha256=PROCESSED_SHA256):
    path = Path(csv_path)
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= 4*1024*1024,
            'missing or unsafe processed NASA source CSV')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    require(digest == expected_sha256,
            'processed NASA CSV SHA256 differs from pinned repo snapshot')
    with path.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == COLUMNS, 'processed NASA source columns differ')
        groups = {key: [] for key in CELLS}
        for row in reader:
            require(None not in row and row['battery_id'] in groups and
                    row['source'] == SOURCE and row['measurement_context'] == CONTEXT,
                    'unrecognized NASA cell, source or context')
            try:
                cycle = int(row['discharge_index'])
                capacity = float(row['capacity_ah'])
            except (ValueError, TypeError) as exc:
                raise SeriesError('invalid cycle or capacity') from exc
            require(cycle >= 1 and math.isfinite(capacity) and capacity > 0,
                    'invalid capacity or discharge index')
            groups[row['battery_id']].append((cycle, capacity))
    result = []
    for name in CELLS:
        rows = groups[name]
        require(rows, 'original NASA lab cell missing')
        indexes = [x[0] for x in rows]
        values = [x[1] for x in rows]
        require(indexes == list(range(1, len(indexes)+1)),
                'duplicate, missing, or unordered discharge index')
        result.append({
            'cell_id': name, 'cycles': len(indexes),
            'first_capacity_ah': values[0], 'last_capacity_ah': values[-1],
            'last_relative_soh_pct': 100*values[-1]/values[0],
            'capacity_increase_steps': sum(b > a for a, b in zip(values, values[1:])),
        })
    count = sum(x['cycles'] for x in result)
    require(count == 636 and [x['cycles'] for x in result] == [168,168,168,132],
            'original 636-row / 4-cell processed source identity differs')
    return {'status': 'PROCESSED_LAB_CAPACITY_SERIES_NOT_EV_PACK_VALIDATION',
            'source_sha256': digest, 'processed_records': count,
            'cells': result, 'primary_nasa_mat_reextracted': False,
            'physical_ev_fault_labels_available': False,
            'road_ev_pack_soh_validated': False}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--csv', type=Path, required=True)
    args = p.parse_args(argv)
    try:
        report = audit(args.csv)
        code = 0
    except (SeriesError, OSError, ValueError, TypeError) as exc:
        report = {'status': 'BLOCKED_SOURCE_NOT_VERIFIED',
                  'error_type': type(exc).__name__,
                  'reason': str(exc)[:160] if type(exc) is SeriesError else None,
                  'road_ev_pack_soh_validated': False}
        code = 2
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return code

if __name__ == '__main__':
    raise SystemExit(main())
