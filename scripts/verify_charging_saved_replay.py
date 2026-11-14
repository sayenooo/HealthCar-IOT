"""Replay pinned Charging sources through frozen runtime models, without fitting.

Checks all available archived events, independent raw-session history features,
quality states, and single-call versus per-post batch risk predictions.
"""
import argparse
from collections import Counter
import hashlib
from itertools import groupby
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from verify_battery_saved_replay import assert_result_matches
from run_component_checks import sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/charging/scripts')]
from charging_runtime import (ChargingCurrentRuntime, ChargingSessionRiskRuntime,
                              SOURCES, NUM, CAT, FLAGS,
                              frozen_training_month_encoding)
from healthcar.component_results import adapt_result


def verify_package(package):
    registry = json.loads((ROOT / 'components/research_packages.json').read_text())['packages']['charging']
    if registry['sha256'] != SOURCES['package_sha256']:
        raise ValueError('Source binding does not match package registry')
    for name, expected in SOURCES['files_sha256'].items():
        if sha256(package / name) != expected:
            raise ValueError('Package hash mismatch: ' + name)


def replay(package, emit):
    counts = Counter()
    grid = pd.read_parquet(package / 'data/processed/charging_grid_100ms.parquet')
    grid = grid[grid.trial_id.isin(SOURCES['trials'])]
    quality_frame = pd.read_csv(package / 'results/monitoring/input_quality.csv')
    quality = {(r.trial_id, round(r.time_s, 9)):r.status for r in quality_frame.itertuples()}
    if len(quality) != len(quality_frame):
        raise ValueError('Duplicate input quality references')
    bundles = {i:joblib.load(package / f'results/monitoring/models/fold{i}.joblib') for i in range(4)}
    with (package / 'results/monitoring/healthcar_charging_results.jsonl').open(encoding='utf-8') as stream:
        groups = iter(groupby((json.loads(line) for line in stream), lambda e:e['asset_id'].removeprefix('OSF94gkc_trial_')))
        for trial, rows in grid.groupby('trial_id', sort=True):
            ref_trial, events = next(groups)
            if ref_trial != trial:
                raise ValueError('Trial ordering mismatch')
            expected = {}
            for event in events:
                if event['estimate'] is None:
                    counts['current_legacy_quality_records'] += 1
                    continue
                key = event['task'], round(event['as_of'], 9)
                if key in expected:
                    raise ValueError('Duplicate reference event')
                expected[key] = adapt_result(event)
            runtime = ChargingCurrentRuntime(trial, bundles[SOURCES['trials'][trial]['fold']])
            for row in rows.sort_values('time_s').to_dict('records'):
                row['source_id'] = runtime.source_id
                result = runtime.step(row)
                key = trial, round(row['time_s'], 9)
                if result['input_quality'] != quality.pop(key, 'ok'):
                    raise ValueError('Input quality mismatch: ' + str(key))
                counts['current_input_'+result['input_quality']] += 1
                counts['current_input_snapshots'] += 1
                for kind in ('monitoring', 'expectation'):
                    actual = result[kind]
                    reference = expected.pop((actual['task'], round(row['time_s'], 9)), None)
                    if reference is not None:
                        assert_result_matches(actual, reference, trial)
                        counts['current_available_reference_matches'] += 1
                    elif actual['status'] == 'available':
                        raise ValueError('Unexpected available current result')
                    counts['current_'+kind+'_'+actual['status']] += 1
                    counts['current_'+kind+'_notifications'] += actual['decision']['notification']
                    emit(actual)
            if expected:
                raise ValueError('Unconsumed trial reference')
            counts['controlled_recordings'] += 1
            if counts['controlled_recordings'] % 40 == 0:
                print('Current recordings:', counts['controlled_recordings'], flush=True)
        if next(groups, None) is not None or quality:
            raise ValueError('Unconsumed current references')
    with ZipFile(package / 'data/transactions_source/Dataset.zip') as source:
        with source.open('Dataset/Charging_Data.csv') as csv:
            raw = pd.read_csv(csv, encoding='gb18030', usecols=['Start Time','End Time']+CAT+FLAGS)
    if len(raw) != SOURCES['session_source']['row_count']:
        raise ValueError('Raw session count mismatch')
    raw['row_id'] = np.arange(len(raw))
    for old, new in [('Start Time','start'), ('End Time','end')]:
        raw[new] = pd.to_datetime(raw[old].str.replace('\\t','',regex=False).str.strip(), errors='coerce')
    for c in CAT:
        raw[c] = raw[c].astype(str).str.replace('\\t','',regex=False).str.strip()
    raw = raw[raw.start.notna() & raw.end.notna() & raw.end.gt(raw.start)]
    features = pd.read_parquet(package / 'results/session_risk/session_features.parquet')
    # This encoder reads ONLY SHA-pinned TRAIN calendar values, never test rows/labels.
    month_encoding = frozen_training_month_encoding(features)
    references = {}
    with (package / 'results/session_risk/healthcar_session_risk_results.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            event = json.loads(line)
            key = int(event['source_id'].split('row_')[1])
            if key in references:
                raise ValueError('Duplicate session reference')
            references[key] = adapt_result(event)
    bundle = joblib.load(package / 'results/session_risk/session_risk_model.joblib')
    for post, rows in raw.groupby(CAT[0], sort=True):
        runtime = ChargingSessionRiskRuntime(post, bundle,
                                             training_month_encoding=month_encoding)
        for row in rows.to_dict('records'):
            row.update(source_id='Figshare28182251v3:row_'+str(row['row_id']), reported_at=row['end'])
            runtime.record_completion(row)
        runtime.confirm_history_through(SOURCES['session_source']['end'])
        starts = []
        for row in features[features[CAT[0]] == post].sort_values(['start','row_id']).to_dict('records'):
            actual = runtime._features_at(row['start'], row)
            if (not np.allclose([actual[k] for k in NUM], [row[k] for k in NUM], atol=1e-12, rtol=0)
                    or actual['history_max_end_ns'] != row['history_max_end_ns']):
                raise ValueError('Raw history feature mismatch: ' + str(row['row_id']))
            counts['session_history_rows_matched'] += 1
            if row['role'] == 'test':
                starts.append({**{k:row[k] for k in CAT}, 'start':row['start'], 'row_id':row['row_id'],
                               'source_id':'Figshare28182251v3:row_'+str(row['row_id'])})
        results = runtime.step_many(starts)
        for row, actual in zip(starts, results):
            assert_result_matches(actual, references.pop(row['row_id']), str(row['row_id']))
            counts['session_available_reference_matches'] += 1
            counts['session_risk_'+actual['status']] += 1
            counts['session_risk_notifications'] += actual['decision']['notification']
            emit(actual)
        single = ChargingSessionRiskRuntime(post, bundle,
                                            training_month_encoding=month_encoding)
        single._completed = runtime._completed.copy()
        single.confirm_history_through(SOURCES['session_source']['end'])
        for row, expected in zip(starts[:3], results[:3]):
            assert_result_matches(single.step(row), expected)
            counts['session_single_call_matches'] += 1
        counts['reported_post_ids'] += 1
        if counts['reported_post_ids'] % 20 == 0:
            print('Reported posts:', counts['reported_post_ids'], flush=True)
    if references:
        raise ValueError('Unconsumed session references')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runtime-output', type=Path, required=True)
    args = parser.parse_args()
    package = args.package_root.resolve()
    output, runtime_output = args.output.resolve(), args.runtime_output.resolve()
    partial = runtime_output.with_suffix(runtime_output.suffix+'.partial')
    if output == runtime_output or output == partial or any(p.exists() or p.is_relative_to(package) for p in (output,runtime_output,partial)):
        parser.error('Outputs must be distinct new files outside the source package')
    verify_package(package)  # Validate bytes before deserializing model objects.
    digest, examples, total = hashlib.sha256(), {}, 0
    runtime_output.parent.mkdir(parents=True, exist_ok=True)
    with partial.open('xb') as writer:
        def emit(result):
            nonlocal total
            encoded = (json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False)+'\n').encode()
            writer.write(encoded)
            digest.update(encoded)
            total += 1
            key = result['task']+':'+result['status']+(':'+str(result['decision']['notification']) if result['status']=='available' else ':'+result['unavailable_reason'])
            examples.setdefault(key, result)
        with threadpool_limits(limits=2):
            counts = replay(package, emit)
    partial.rename(runtime_output)
    summary = dict(all_passed=True, counts=dict(counts), runtime_records=total, runtime_sha256=digest.hexdigest(),
        runtime_numeric_atol=1e-9, history_numeric_atol=1e-12, package_sha256=SOURCES['package_sha256'],
        source_sha256=SOURCES['files_sha256'], examples=examples,
        scope='Frozen source-specific Charging replay. Per-post batched risk plus three single calls per post. Outcome availability assumed equal to reported end for this retrospective source. No physical EV failure probability or acceptance change.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('examples','source_sha256')}, indent=2))


if __name__ == '__main__':
    main()
