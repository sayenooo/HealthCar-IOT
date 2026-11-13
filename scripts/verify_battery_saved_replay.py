"""Replay hash-verified BMW inputs with frozen models from a supplied Battery package.

No training, retuning, network fetches, or writes to the supplied package.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd


def assert_result_matches(actual, expected, path='result'):
    """Exact structure/text/flags, with 1e-9 absolute tolerance for serialized floats."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            raise ValueError(path + ': changed result fields')
        for key in expected:
            assert_result_matches(actual[key], expected[key], path + '.' + key)
    elif type(expected) in (int, float):
        if type(actual) not in (int, float) or not np.isclose(actual, expected, atol=1e-9, rtol=0):
            raise ValueError(path + ': changed numeric value')
    elif type(actual) is not type(expected) or actual != expected:
        raise ValueError(path + ': changed metadata/decision')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runtime-output', type=Path, help='Optional new JSONL file of results computed directly from measurements')
    args = parser.parse_args()
    package = args.package_root.resolve()
    if args.runtime_output and args.runtime_output.exists():
        parser.error('--runtime-output already exists; choose a new file')
    # Check packaged artifacts before loading trusted research model objects.
    manifest = json.loads((package / 'EVIDENCE_SHA256.json').read_text())
    for name, expected in manifest.items():
        if name.startswith(('data/', 'results/models/', 'results/battery_monitoring_replay', 'results/healthcar_battery_events')):
            if hashlib.sha256((package / name).read_bytes()).hexdigest() != expected:
                raise ValueError('Package hash mismatch: ' + name)
    scripts = Path(__file__).resolve().parents[1] / 'components/battery/scripts'
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location('battery_replay_runtime', scripts / 'run_battery.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    from battery_runtime import BMWVoltageRuntime
    from healthcar.component_results import adapt_result
    module.ROOT = package
    frame, source_audit = module.load_bmw(write_outputs=False)
    saved = pd.read_csv(package / 'results/battery_monitoring_replay.csv')
    expected_events = {}
    for line in (package / 'results/healthcar_battery_events.jsonl').read_text(encoding='utf-8').splitlines():
        event = json.loads(line)
        if event['task'] == 'voltage_monitoring':
            key = event['source_id'], event['as_of']
            if key in expected_events:
                raise ValueError('Duplicate reference event')
            expected_events[key] = adapt_result(event)
    runtime_results = []
    total = notifications = 0
    for trip, rows in frame.groupby('trip_id'):
        artifact = joblib.load(package / 'results/models' / (trip + '.joblib'))
        monitor = module.StreamMonitor(**artifact)
        runtime = BMWVoltageRuntime(trip_id=trip, **artifact)
        for row in rows.to_dict('records'):
            result = runtime.step(row)
            key = result['identity']['source_id'], result['timing']['as_of']
            assert_result_matches(result, expected_events.pop(key), trip)
            runtime_results.append(result)
        actual = pd.DataFrame([monitor.step(row) for row in rows.to_dict('records')])
        expected = saved[saved.trip_id == trip].reset_index(drop=True)
        if len(actual) != len(expected):
            raise ValueError(trip + ': replay length changed')
        for key in ('status', 'notification', 'review'):
            if not actual[key].equals(expected[key]):
                raise ValueError(trip + ': changed ' + key)
        for key in ('expected_voltage_v', 'residual_v', 'threshold_v'):
            if not np.allclose(actual[key], expected[key], atol=1e-9, rtol=0, equal_nan=True):
                raise ValueError(trip + ': changed ' + key)
        scored = actual.status == 'scored'
        if not actual.loc[scored, 'recommendation'].equals(expected.loc[scored, 'recommendation']):
            raise ValueError(trip + ': recommendations changed')
        total += len(actual)
        notifications += int(actual.notification.sum())
    if total != len(saved):
        raise ValueError('Unmatched saved replay rows')
    if expected_events or len(runtime_results) != total:
        raise ValueError('Unmatched runtime/reference events')
    encoded = ''.join(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n'
                      for result in runtime_results).encode('utf-8')
    if args.runtime_output:
        args.runtime_output.parent.mkdir(parents=True, exist_ok=True)
        with args.runtime_output.open('xb') as output:
            output.write(encoded)
    result = dict(all_passed=True, trips=len(source_audit),
                  source_rows=sum(x['source_rows'] for x in source_audit),
                  replay_rows=total, notifications=notifications,
                  runtime_records=len(runtime_results), runtime_available=sum(r['status']=='available' for r in runtime_results),
                  runtime_unavailable=sum(r['status']=='unavailable' for r in runtime_results),
                  runtime_matches_reference=True, runtime_numeric_atol=1e-9,
                  runtime_sha256=hashlib.sha256(encoded).hexdigest(),
                  scope='Frozen BMW voltage replay only; no NC2023 or full Battery acceptance.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

