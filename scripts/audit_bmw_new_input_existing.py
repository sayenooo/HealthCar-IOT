"""Independent read-only audit of eight prior BMW new-input CLI outputs.

Revalidates the pinned original ZIP, primary raw 0.1-second source windows,
submitted CSV and frozen artifact hashes, output stream hashes and archived
reference results. Does NOT rerun the model; does NOT imply independent EVs.
"""
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from run_bmw_new_input import BMW, load_manifest, decode_measurements, sha256_file
from healthcar.bmw_raw_windows import audit_original_bmw_zip
from verify_bmw_new_input_end_to_end import (
    EXPECTED_ZIP_SHA, load_reference, compare_new_results, EndToEndError,
)

ROOT = Path(__file__).resolve().parents[1]


def require(value, message):
    if not value:
        raise EndToEndError(message)


def checked_json(path):
    require(path.is_file() and not path.is_symlink() and
            0 < path.stat().st_size < 2 * 1024 * 1024,
            'missing/unsafe local evidence: ' + path.name)
    return json.loads(path.read_text(encoding='utf-8'))


def audit(archive_path, run_dir):
    archive, run_dir = Path(archive_path).resolve(), Path(run_dir).resolve()
    require(archive.is_file() and not archive.is_symlink() and
            sha256_file(archive) == EXPECTED_ZIP_SHA,
            'original Battery archive is not pinned/available')
    require(run_dir.is_dir() and not run_dir.is_symlink(),
            'existing local run directory unavailable')
    registry = checked_json(ROOT / 'components/research_packages.json')['packages']
    reference = load_reference(archive)
    rows = []
    with ZipFile(archive) as z:
        original_evidence = json.loads(z.read('HealthCar_Battery/EVIDENCE_SHA256.json'))
        for trip, (blob, count) in sorted(BMW.items()):
            prepared, scored = run_dir / (trip + '_source'), run_dir / (trip + '_scored')
            for directory in (prepared, scored):
                require(directory.is_dir() and not directory.is_symlink(),
                        'missing source/scored directory for ' + trip)
            manifest_path = prepared / 'manifest.json'
            csv_path = prepared / 'completed_windows.csv'
            generated = checked_json(prepared / 'input_generation_summary.json')
            manifest = load_manifest(manifest_path, registry)
            require(manifest['trip_id'] == trip and
                    sha256_file(csv_path) == manifest['input_sha256'] and
                    generated.get('source_lineage_verified') is True and
                    generated.get('input_csv_sha256') == manifest['input_sha256'] and
                    generated.get('original_zip_sha256') == EXPECTED_ZIP_SHA,
                    'input source declaration mismatch: ' + trip)
            measurements = decode_measurements(csv_path, manifest)
            original = audit_original_bmw_zip(
                archive, trip, measurements, EXPECTED_ZIP_SHA, blob, count)
            require(original['matched_submitted_windows'] == len(measurements) and
                    generated.get('complete_windows_exported') == len(measurements),
                    'original raw-source window counts differ: ' + trip)

            report = checked_json(scored / 'summary.json')
            stream = scored / 'battery_new_input_results.jsonl'
            require(stream.is_file() and not stream.is_symlink() and
                    report.get('status') == 'passed' and
                    report.get('task') == 'voltage_monitoring' and
                    report.get('trip_id') == trip and
                    report.get('records') == len(measurements) and
                    report.get('source_input_bytes_sha256_verified') == manifest['input_sha256'] and
                    report.get('input_means_raw_sample_provenance_verified') is True and
                    report.get('raw_source_window_audit') == original and
                    report.get('original_model_package_sha256_verified') == EXPECTED_ZIP_SHA and
                    report.get('source_asset_id_unverified') is True and
                    report.get('g5_full_acceptance') is False and
                    report.get('g6_independent_ev_acceptance') is False and
                    report.get('no_automated_physical_fault_diagnosis') is True and
                    report.get('runtime_results_sha256') == sha256_file(stream),
                    'new-input output attestation mismatch: ' + trip)
            member = 'HealthCar_Battery/results/models/' + trip + '.joblib'
            member_hash = sha256_file_from_bytes(z.read(member))
            require(member_hash == original_evidence['results/models/' + trip + '.joblib'] and
                    member_hash == report['frozen_model_artifact_sha256'],
                    'frozen model artifact differs: ' + trip)
            records = [json.loads(line) for line in stream.read_text(encoding='utf-8').splitlines()]
            compare = compare_new_results(reference, trip, records)
            require(compare['windows'] == len(measurements) and
                    compare['scored'] == report.get('available') and
                    len(measurements) - compare['scored'] == report.get('unavailable') and
                    compare['notifications'] == report.get('research_notifications'),
                    'reference/current result count mismatch: ' + trip)
            rows.append(compare)
    return {
        'schema_version': 'healthcar.g5_bmw_existing_artifact_audit.v1',
        'status': 'passed', 'audit_mode': 'recheck_existing_outputs_without_model_rerun',
        'original_battery_zip_sha256_verified': EXPECTED_ZIP_SHA,
        'all_eight_submitted_windows_verified_against_original_10hz_sources': True,
        'all_frozen_model_entry_hashes_verified': True,
        'all_original_saved_reference_values_and_decisions_match': True,
        'trips': len(rows), 'complete_windows': sum(x['windows'] for x in rows),
        'scored_predictions_compared': sum(x['scored'] for x in rows),
        'research_notifications': sum(x['notifications'] for x in rows),
        'max_prediction_abs_difference_v': max(x['max_absolute_reference_prediction_difference_v'] for x in rows),
        'original_wrapper_uninterrupted_execution_proven': False,
        'five_component_g5_accepted': False,
        'independent_ev_fault_validation': False,
        'per_trip': rows,
    }


def sha256_file_from_bytes(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-battery-zip', type=Path, required=True)
    parser.add_argument('--existing-run-dir', type=Path, required=True)
    parser.add_argument('--audit-output', type=Path, required=True)
    args = parser.parse_args(argv)
    out = args.audit_output.resolve()
    if out.exists() or not out.parent.is_dir():
        parser.error('audit output must be a new file in an existing directory')
    try:
        result = audit(args.original_battery_zip, args.existing_run_dir)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        result = {'schema_version':'healthcar.g5_bmw_existing_artifact_audit.v1',
                  'status':'failed', 'do_not_consume':True,
                  'error':str(exc), 'five_component_g5_accepted':False}
    with out.open('x',encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='per_trip'},indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
