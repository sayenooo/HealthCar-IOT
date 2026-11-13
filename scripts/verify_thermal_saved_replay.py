"""Causal frozen Thermal replay, with evaluation-only and online outputs separated.

Every archived available result must match. Forecasts are also issued when a
future evaluation target is missing; future availability never gates inference.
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
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'components/thermal/scripts')]
from thermal_runtime import ThermalSessionRuntime, SOURCES, HORIZONS, CFG
from healthcar.component_results import adapt_result
from verify_battery_saved_replay import assert_result_matches


def verify_package(package):
    registry = json.loads((ROOT/'components/research_packages.json').read_text())['packages']['thermal']
    if SOURCES['package_sha256'] != registry['sha256']:
        raise ValueError('Pinned package mismatch')
    for name, sha in SOURCES['files_sha256'].items():
        if hashlib.sha256((package/name).read_bytes()).hexdigest() != sha:
            raise ValueError('Package hash mismatch: '+name)



def load_original_verified_grid(original_grid_path):
    """Restore the same pinned original source clock with or without PyArrow.

    Caller must verify the original immutable source package *first*.
    The fallback additionally verifies the pinned Parquet member SHA-256.
    No arbitrary new telemetry or altered source is accepted.
    """
    try:
        grid = pd.read_parquet(original_grid_path)
    except ImportError:
        from read_pinned_thermal_grid import decode_pinned_grid
        grid = decode_pinned_grid(original_grid_path.read_bytes())
    from read_pinned_thermal_grid import original_source_timestamp
    # PyArrow's reader used to bypass the clock restoration performed by
    # the source-only decoder. Exactly one original source timestamp column
    # needs microsecond restoration; this is idempotent on the fallback.
    if 'ambient_source_time' not in grid:
        raise ValueError('Missing original ambient sensor clock')
    grid['ambient_source_time'] = original_source_timestamp(
        'ambient_source_time', grid['ambient_source_time']
    )
    return grid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--runtime-output', type=Path, required=True)
    parser.add_argument('--asset', choices=tuple(CFG['vehicles']), default=None,
                        help='Verify one complete original CUPRA vehicle shard')
    args = parser.parse_args(); package = args.package_root.resolve()
    partial = args.runtime_output.with_name(args.runtime_output.name+'.partial')
    paths = [args.output, args.runtime_output, partial]
    if len({p.resolve() for p in paths}) != len(paths):
        parser.error('Output paths must be different')
    if any(p.exists() or p.resolve().is_relative_to(package) for p in paths):
        parser.error('Outputs must be new files outside the package')
    verify_package(package)
    selected_assets = (args.asset,) if args.asset is not None else tuple(CFG['vehicles'])
    expected = {}; legacy_quality_count = 0
    def key(r):
        return (r['identity']['asset_id'], r['identity']['source_id'], r['task'], r['timing']['as_of'], r['prediction']['horizon'])
    for line in (package/'results/healthcar_common_results.jsonl').open(encoding='utf-8'):
        event = json.loads(line)
        if event['asset_id'] not in selected_assets:
            continue
        if event['estimate'] is None:
            legacy_quality_count += 1
            continue
        r = adapt_result(event)
        if key(r) in expected: raise ValueError('Duplicate available reference')
        expected[key(r)] = r
    available_reference_count = len(expected)
    quality = pd.read_csv(package/'results/input_quality_log.csv')
    quality = quality[quality.asset_id.isin(selected_assets)]
    expected_quality = {(r.asset_id, r.session_id, pd.Timestamp(r.time).isoformat()): r.status for r in quality.itertuples()}
    if len(expected_quality) != len(quality) or len(quality) != legacy_quality_count:
        raise ValueError('Ambiguous quality reference')
    original_grid_path = package/'data/processed/thermal_grid_10s.parquet'
    grid = load_original_verified_grid(original_grid_path)
    grid = grid[grid.asset_id.isin(selected_assets)]
    counts = Counter(); examples = {}; digest = hashlib.sha256(); sessions = 0
    args.runtime_output.parent.mkdir(parents=True, exist_ok=True)
    with partial.open('xb') as output:
        for asset in selected_assets:
            bundles = {h: joblib.load(package/f'results/models/{asset}_h{h}.joblib') for h in HORIZONS}
            for session, rows in grid[grid.asset_id==asset].groupby('session_id', sort=True):
                runtime = ThermalSessionRuntime(asset_id=asset, session_id=session, bundles=bundles)
                sessions += 1
                for row in rows.sort_values('time').to_dict('records'):
                    result = runtime.step(row)
                    qkey = (asset, session, pd.Timestamp(row['time']).isoformat())
                    stated_quality = expected_quality.pop(qkey, 'ok')
                    if result['input_quality'] != stated_quality:
                        raise ValueError(f'Changed causal feature quality at {qkey}: {result["input_quality"]} != {stated_quality}')
                    counts['input_'+result['input_quality']] += 1
                    for r in [result['monitoring'], *result['forecasts'].values()]:
                        ref = expected.pop(key(r), None)
                        if ref is not None:
                            assert_result_matches(r, ref)
                            counts['reference_matches'] += 1
                        elif r['status'] == 'available':
                            if r['task'] != 'coolant_inlet_temperature_forecast':
                                raise ValueError('Unexpected additional monitoring assessment')
                            counts['additional_forecasts_without_evaluation_target'] += 1
                        counts[r['status']] += 1; counts['records'] += 1
                        counts['notifications'] += r['decision']['notification']
                        tag = ('notification' if r['decision']['notification'] else
                               'unavailable' if r['status']=='unavailable' else
                               'monitoring' if r['task']=='coolant_inlet_temperature_monitoring' else 'forecast')
                        examples.setdefault(tag, r)
                        encoded = (json.dumps(r, ensure_ascii=False, sort_keys=True, allow_nan=False)+'\n').encode()
                        output.write(encoded); digest.update(encoded)
            print(asset+' complete: '+str(counts['records'])+' result records', flush=True)
    if expected or expected_quality or counts['reference_matches'] != available_reference_count or counts['records'] != 4*len(grid):
        raise ValueError('Unmatched reference rows')
    partial.rename(args.runtime_output)
    summary = dict(all_passed=True, input_boundary='pinned causal 10-second snapshots with source timestamps and ages',
        physical_vehicles=len(selected_assets), selected_asset=args.asset,
        recording_segments=sessions, input_snapshots=len(grid),
        runtime_counts=dict(counts), available_reference_records=available_reference_count,
        legacy_input_quality_records=legacy_quality_count, all_available_references_match=True,
        all_causal_feature_quality_states_match=True, numeric_atol=1e-9,
        runtime_sha256=digest.hexdigest(), source_sha256=SOURCES['files_sha256'], examples=examples,
        comparison_scope='All archived available results and all input-feature quality states; additional causal forecasts are not new validation samples.',
        scope='Four TUM CUPRA Born temperature-research vehicles; no diagnosed cooling faults, overheating threshold, RUL or final vehicle integration.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as target: target.write(json.dumps(summary, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k:v for k,v in summary.items() if k not in {'source_sha256','examples'}}, indent=2), flush=True)


if __name__ == '__main__':
    main()
