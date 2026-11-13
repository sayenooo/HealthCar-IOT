"""Read-only standard-library original Thermal archive integrity preflight.

Verifies only immutable source package evidence and archived counts. This
NEVER reads Parquet row values, unpickles models, infers or validates EV faults.
"""
import argparse
import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
import time
import zipfile

EXPECTED_PACKAGE_SHA = '6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4'
EXPECTED_GRID_SHA = 'a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe'
ROOT = 'HealthCar_Thermal/'
VEHICLES = ('CUP2', 'CUP3', 'CUP4', 'CUP5')
HORIZONS = (10, 30, 60, 120)
EXPECTED_SNAPSHOTS = 90579
EXPECTED_SEGMENTS = 1683
EXPECTED_REFERENCE_EVENTS = 169208
LIMIT_MANIFEST = 100000
LIMIT_SUMMARY = 250000
LIMIT_RESULT_BYTES = 250000000


class PreflightError(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise PreflightError(message)


def digest_file(path):
    h = hashlib.sha256()
    with path.open('rb') as source:
        for part in iter(lambda: source.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def verified_bytes(z, member, evidence, *, limit=None, count_lines=False):
    fullname = ROOT + member
    require(z.namelist().count(fullname) == 1,
            'missing/duplicate original ZIP member: ' + member)
    metadata = z.getinfo(fullname)
    require(not metadata.is_dir() and metadata.file_size > 0,
            'invalid original ZIP member: ' + member)
    require(limit is None or metadata.file_size <= limit,
            'oversized original member: ' + member)
    require(member in evidence, 'original evidence missing entry: ' + member)
    h, count = hashlib.sha256(), 0
    with z.open(metadata) as src:
        for part in iter(lambda: src.read(1 << 20), b''):
            h.update(part)
            if count_lines:
                count += part.count(b'\n')
    require(h.hexdigest() == evidence[member],
            'original member SHA-256 mismatch: ' + member)
    return {'sha256': h.hexdigest(), 'bytes': metadata.file_size,
            'lines': count if count_lines else None}


def audit(archive):
    started = time.monotonic()
    archive = Path(archive).resolve()
    require(archive.is_file() and not archive.is_symlink(),
            'original Thermal ZIP missing or symlink')
    require(digest_file(archive) == EXPECTED_PACKAGE_SHA,
            'unapproved original Thermal ZIP SHA-256')
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)),
                'original ZIP contains duplicate member names')
        evidence_path = ROOT + 'EVIDENCE_SHA256.json'
        require(names.count(evidence_path) == 1,
                'original evidence manifest missing/duplicated')
        require(z.getinfo(evidence_path).file_size <= LIMIT_MANIFEST,
                'original manifest unexpectedly large')
        evidence = json.loads(z.read(evidence_path))
        require(isinstance(evidence, dict) and all(
            isinstance(value, str) and len(value) == 64 for value in evidence.values()),
            'malformed original evidence SHA manifest')
        key_members = [
            'protocol.json', 'data/source_manifest.json',
            'data/processed/thermal_grid_10s.parquet',
            'results/source_audit.csv', 'results/input_quality_log.csv',
            'results/execution_summary.json',
            'results/healthcar_common_results.jsonl',
            'results/healthcar_thermal_events.jsonl',
            'results/healthcar_thermal_quality.jsonl',
        ]
        key_members += [f'data/raw/{v}.parquet' for v in VEHICLES]
        key_members += [f'results/models/{v}_h{h}.joblib'
                        for v in VEHICLES for h in HORIZONS]
        checks = {
            member: verified_bytes(
                z, member, evidence, limit=LIMIT_RESULT_BYTES,
                count_lines=member.endswith('.jsonl'))
            for member in key_members
        }
        require(checks['data/processed/thermal_grid_10s.parquet']['sha256'] ==
                EXPECTED_GRID_SHA, 'pinned 10-second grid SHA-256 mismatch')
        for member in ('data/processed/thermal_grid_10s.parquet',) + tuple(
                f'data/raw/{v}.parquet' for v in VEHICLES):
            source = z.read(ROOT + member)
            require(source[:4] == b'PAR1' and source[-4:] == b'PAR1',
                    'invalid Parquet magic: ' + member)
        audited = list(csv.DictReader(StringIO(
            z.read(ROOT + 'results/source_audit.csv').decode('utf-8'))))
        require(len(audited) == len(VEHICLES) and
                {row['asset_id'] for row in audited} == set(VEHICLES),
                'original per-vehicle source audit changed')
        snapshots = sum(int(row['grid_rows']) for row in audited)
        segments = sum(int(row['sessions']) for row in audited)
        require(snapshots == EXPECTED_SNAPSHOTS and
                segments == EXPECTED_SEGMENTS,
                'original source grid/segment totals changed')
        summary_path = ROOT + 'results/execution_summary.json'
        require(z.getinfo(summary_path).file_size <= LIMIT_SUMMARY,
                'original execution summary too large')
        summary = json.loads(z.read(summary_path))
        require(summary.get('all_checks_passed') is True and
                summary.get('checks') == 82,
                'original frozen research integrity summary differs')
        require(summary.get('replay', {}).get('events') ==
                EXPECTED_REFERENCE_EVENTS and
                summary.get('replay', {}).get('quality_rows') == 36185,
                'original replay/quality count differs')
        require(checks['results/healthcar_thermal_events.jsonl']['lines'] ==
                EXPECTED_REFERENCE_EVENTS and
                checks['results/healthcar_thermal_quality.jsonl']['lines'] ==
                36185 and
                checks['results/healthcar_common_results.jsonl']['lines'] ==
                205393,
                'original model/quality/common reference stream count differs')
    return {
        'schema_version': 'healthcar.g5_thermal_original_archive_preflight.v1',
        'status': 'passed', 'read_only': True,
        'original_zip_sha256_verified': EXPECTED_PACKAGE_SHA,
        'original_grid_sha256_verified': EXPECTED_GRID_SHA,
        'source_vehicles': list(VEHICLES),
        'source_vehicle_count': len(VEHICLES),
        'original_completed_snapshots_from_pinned_source_audit': snapshots,
        'source_recording_segments_from_pinned_source_audit': segments,
        'original_model_horizon_entries_sha256_verified': len(VEHICLES) * len(HORIZONS),
        'archived_thermal_model_events': EXPECTED_REFERENCE_EVENTS,
        'archived_feature_quality_events': 36185,
        'archived_common_results_total': 205393,
        'original_raw_vehicle_parquets_sha256_verified': len(VEHICLES),
        'verified_member_count': len(key_members),
        'elapsed_wall_seconds': round(time.monotonic() - started, 3),
        'original_parquet_decoded': False,
        'frozen_models_deserialized_or_inferred': False,
        'original_thermal_new_input_passed': False,
        'five_component_g5_passed': False,
        'independent_ev_fault_validation': False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-thermal-zip', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error('output must be a fresh file in an existing directory')
    try:
        result = audit(args.original_thermal_zip)
    except (PreflightError, OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        result = {
            'schema_version': 'healthcar.g5_thermal_original_archive_preflight.v1',
            'status': 'failed', 'do_not_consume': True,
            'error': str(exc), 'five_component_g5_passed': False,
        }
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
