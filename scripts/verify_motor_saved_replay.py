"""Verify frozen Motor feature-to-result inference, without fitting or package writes.

The input boundary is published completed-record features, not raw waveforms.
Reference events are comparison targets only; future labels are not model input.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/motor/scripts')]
from motor_runtime import CARDS, PaderbornConditionRuntime, PronostiaForecastRuntime
from healthcar.component_results import adapt_result
from verify_battery_saved_replay import assert_result_matches


def verify_package(package):
    # Trust the repository-pinned manifest, not a manifest supplied with the models.
    manifest = json.loads((ROOT / 'components/motor/EVIDENCE_SHA256.json').read_text())
    names = ['results/full_ingestion/paderborn_features.csv',
             'results/full_ingestion/pronostia_features.csv', 'results/models/motor_events.jsonl']
    names += [f'results/models/A_fold{i}_fusion.joblib' for i in range(1, 4)]
    names += [f'results/models/B_fold{i}.joblib' for i in range(1, 7)]
    hashes = {}
    for name in names:
        actual = hashlib.sha256((package / name).read_bytes()).hexdigest()
        if actual != manifest[name]:
            raise ValueError('Package hash mismatch: ' + name)
        hashes[name] = actual
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runtime-output', type=Path, required=True)
    args = parser.parse_args()
    package = args.package_root.resolve()
    for path in (args.output, args.runtime_output):
        if path.exists() or path.resolve().is_relative_to(package):
            parser.error('Outputs must be new files outside the source package')
    if args.output.resolve() == args.runtime_output.resolve():
        parser.error('Output paths must be different')
    hashes = verify_package(package)
    expected = {}
    def key(event):
        return event['task'], event['identity']['asset_id'], event['identity']['source_id'], event['timing']['as_of']
    for line in (package / 'results/models/motor_events.jsonl').read_text(encoding='utf-8').splitlines():
        result = adapt_result(json.loads(line))
        if key(result) in expected:
            raise ValueError('Duplicate reference event')
        expected[key(result)] = result
    total_reference = len(expected)
    results = []
    def accept(result):
        if result['status'] == 'available':
            reference = expected.pop(key(result))
            assert_result_matches(result, reference)
        elif result['task'] != 'future_vibration_indicator' or result['unavailable_reason'] != 'insufficient_valid_history':
            raise ValueError('Unexpected unavailable result in pinned cohort')
        results.append(result)
    a = pd.read_csv(package / 'results/full_ingestion/paderborn_features.csv')
    a['source_time'] = pd.to_datetime(a.source_datetime, format='%d.%m.%Y %H:%M:%S')
    for fold, roles in enumerate(CARDS[0]['split'], 1):
        artifact = joblib.load(package / f'results/models/A_fold{fold}_fusion.joblib')
        for bearing in roles['test']:
            runtime = PaderbornConditionRuntime(bearing_id=bearing, artifact=artifact)
            records = a[a.bearing_id == bearing].sort_values(['source_time', 'source_member'])
            for row in records.to_dict('records'):
                accept(runtime.step(dict(row, asset_id='PADERBORN_' + bearing)))
    b = pd.read_csv(package / 'results/full_ingestion/pronostia_features.csv')
    for fold, roles in enumerate(CARDS[1]['split'], 1):
        artifact = joblib.load(package / f'results/models/B_fold{fold}.joblib')
        bearing = roles['test'][0]
        runtime = PronostiaForecastRuntime(bearing_id=bearing, artifact=artifact)
        for row in b[b.bearing_id == bearing].sort_values('elapsed_s').to_dict('records'):
            accept(runtime.step(dict(row, asset_id='PRONOSTIA_' + bearing)))
    available = sum(r['status'] == 'available' for r in results)
    if expected or available != total_reference or len(results) != len(a) + len(b):
        raise ValueError('Unmatched runtime/reference records')
    encoded = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n' for r in results).encode()
    summary = dict(all_passed=True, input_boundary='published completed-record features',
        source_features={'paderborn': len(a), 'pronostia': len(b)},
        physical_bearings={'paderborn': int(a.bearing_id.nunique()), 'pronostia': int(b.bearing_id.nunique())},
        runtime_records=len(results), runtime_available=available, runtime_unavailable=len(results)-available,
        reference_records=total_reference, runtime_matches_reference=True, runtime_numeric_atol=1e-9,
        notifications=sum(r['decision']['notification'] for r in results),
        task_counts=dict(Counter(r['task'] for r in results)), source_sha256=hashes,
        runtime_sha256=hashlib.sha256(encoded).hexdigest(),
        scope='Frozen laboratory bearing monitoring and 300-second vibration forecast; no road-EV validation or RUL.')
    args.runtime_output.parent.mkdir(parents=True, exist_ok=True)
    with args.runtime_output.open('xb') as target:
        target.write(encoded)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as target:
        target.write(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
