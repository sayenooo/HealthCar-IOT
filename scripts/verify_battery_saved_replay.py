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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    package = args.package_root.resolve()
    # Check packaged artifacts before loading trusted research model objects.
    manifest = json.loads((package / 'EVIDENCE_SHA256.json').read_text())
    for name, expected in manifest.items():
        if name.startswith(('data/', 'results/models/', 'results/battery_monitoring_replay')):
            if hashlib.sha256((package / name).read_bytes()).hexdigest() != expected:
                raise ValueError('Package hash mismatch: ' + name)
    scripts = Path(__file__).resolve().parents[1] / 'components/battery/scripts'
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location('battery_replay_runtime', scripts / 'run_battery.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.ROOT = package
    frame, source_audit = module.load_bmw()
    saved = pd.read_csv(package / 'results/battery_monitoring_replay.csv')
    total = notifications = 0
    for trip, rows in frame.groupby('trip_id'):
        artifact = joblib.load(package / 'results/models' / (trip + '.joblib'))
        monitor = module.StreamMonitor(**artifact)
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
    result = dict(all_passed=True, trips=len(source_audit),
                  source_rows=sum(x['source_rows'] for x in source_audit),
                  replay_rows=total, notifications=notifications,
                  scope='Frozen BMW voltage replay only; no NC2023 or full Battery acceptance.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
