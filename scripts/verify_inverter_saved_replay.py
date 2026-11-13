"""Replay frozen IGBT capture features through the common result API, read-only.

No waveform extraction, fitting or retuning. Reference events are used only
for comparison. Source identity and model hashes come from the pinned package.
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
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/inverter/scripts')]
from inverter_runtime import IGBTSessionRuntime, SOURCES
from healthcar.component_results import adapt_result
from verify_battery_saved_replay import assert_result_matches


def verify_package(package):
    registry = json.loads((ROOT / 'components/research_packages.json').read_text())['packages']['inverter']
    if SOURCES['package_sha256'] != registry['sha256']:
        raise ValueError('Pinned package identity mismatch')
    hashes = {}
    for name, expected in SOURCES['files_sha256'].items():
        actual = hashlib.sha256((package / name).read_bytes()).hexdigest()
        if actual != expected:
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
    hashes = verify_package(package)  # Validate every artifact before deserialization.
    expected = {}
    def key(result):
        return (result['task'], result['identity']['asset_id'], result['identity']['source_id'], result['timing']['as_of'])
    for line in (package / 'results/models/inverter_events.jsonl').read_text(encoding='utf-8').splitlines():
        result = adapt_result(json.loads(line))
        if key(result) in expected:
            raise ValueError('Duplicate reference event')
        expected[key(result)] = result
    reference_count = len(expected)
    cohort = pd.read_csv(package / 'results/modeling_cohort.csv')
    results = []
    for role in SOURCES['roles']:
        artifact = joblib.load(package / f"results/models/inverter_fold{role['fold']}.joblib")
        groups = cohort[cohort.device_id == role['test']].groupby('session_id', sort=True)
        for session, rows in groups:
            runtime = IGBTSessionRuntime(device_id=role['test'], session_id=session, artifact=artifact)
            for row in rows.sort_values('epoch').to_dict('records'):
                answers = runtime.step(dict(row, asset_id='NASA_IGBT_' + role['test']))
                for result in answers.values():
                    assert_result_matches(result, expected.pop(key(result)))
                    results.append(result)
    if expected or len(results) != 2 * len(cohort) or len(results) != reference_count:
        raise ValueError('Unmatched runtime/reference records')
    encoded = ''.join(json.dumps(r, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n' for r in results).encode()
    summary = dict(all_passed=True, input_boundary='pre-audited completed-capture features',
        source_captures=len(cohort), physical_devices=int(cohort.device_id.nunique()),
        source_sessions=int(cohort.groupby(['device_id', 'session_id']).ngroups),
        runtime_records=len(results), runtime_available=sum(r['status'] == 'available' for r in results),
        runtime_unavailable=sum(r['status'] == 'unavailable' for r in results), reference_records=reference_count,
        runtime_matches_reference=True, runtime_numeric_atol=1e-9,
        notifications=sum(r['decision']['notification'] for r in results),
        task_counts=dict(Counter(r['task'] for r in results)),
        source_sha256=hashes, runtime_sha256=hashlib.sha256(encoded).hexdigest(),
        scope='Four laboratory IGBTs: conditional Vce monitoring and nominal 60-second forecast; no EV inverter validation or RUL.')
    args.runtime_output.parent.mkdir(parents=True, exist_ok=True)
    with args.runtime_output.open('xb') as target:
        target.write(encoded)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as target:
        target.write(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
