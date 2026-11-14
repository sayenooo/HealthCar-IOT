"""Read-only inventory of Battery v11 final-model freeze readiness.

Reads only existing Git-tracked development evidence. Does not load joblib,
train a model, tune thresholds, open external labels or declare an EV fault PASS.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
BATTERY = PROJECT / 'components' / 'battery' / 'ev_validation'
V11_REL = 'reports/experiments/20261105_feature_augmentation_v11'
POLICIES = frozenset(('all', 'old', 'response', 'combined'))
PROFILES = frozenset(('brand1', 'brand2', 'brand3'))
METHODS = frozenset(f'{view}__{model}' for view in ('old', 'response', 'combined')
                    for model in ('et', 'logistic'))


class ReadinessError(ValueError):
    """Invalid development evidence or misleading model-freeze claim."""


def require(ok, why):
    if not ok:
        raise ReadinessError(why)


def read_json(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink()
            and 0 < path.stat().st_size < 4 * 1024 * 1024,
            'missing or unsafe frozen metadata')
    obj = json.loads(path.read_text(encoding='utf-8'))
    require(isinstance(obj, dict), 'invalid JSON metadata')
    return obj


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def evaluate(root=BATTERY):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), 'unsafe Battery root')
    freeze = read_json(root / 'protocols/feature_augmentation_v11_freeze.json')
    summary = read_json(root / V11_REL / 'summary.json')
    evidence = read_json(root / V11_REL / 'EVIDENCE_SHA256.json')
    legacy = read_json(root / 'models/20261022_brand3_external_transfer/selection_locked_before_test.json')
    require(freeze.get('stage') == 'DEVELOPMENT_ONLY'
            and freeze.get('scope', '').startswith('All347EVs'),
            'v11 is not the originally frozen development-only protocol')
    require(summary.get('status') == 'NESTED_DEVELOPMENT_ONLY'
            and summary.get('source_evs') == 347
            and summary.get('primary_policy') == 'all'
            and summary.get('independent_final_test') is False
            and summary.get('full_battery_ev_validation_passed') is False
            and summary.get('all_profile_primary_gates_met') is False,
            'saved v11 report was changed or promoted')
    hashes = freeze.get('hashes')
    require(isinstance(hashes, dict), 'v11 frozen hash registry missing')
    for rel in ('scripts/feature_augmentation_v11.py',
                'data/processed/vehicle_feature_names.json'):
        path = root / rel
        require(path.is_file() and not path.is_symlink()
                and hashes.get(rel) == sha256_file(path),
                'v11 frozen source was changed: ' + rel)
    selected_path = root / V11_REL / 'selection.csv'
    summary_path = root / V11_REL / 'summary.json'
    for name, path in [('selection.csv', selected_path), ('summary.json', summary_path)]:
        require(path.is_file() and not path.is_symlink()
                and evidence.get(name) == sha256_file(path),
                'saved development evidence was changed: ' + name)
    with selected_path.open('r', newline='', encoding='utf-8') as fp:
        rows = list(csv.DictReader(fp))
    require(len(rows) == 60 and
            all(set(r) == {'source', 'fold', 'policy', 'method'} for r in rows),
            '60 original inner-selected policy/fold rows required')
    found = set()
    primary_methods = set()
    for row in rows:
        try:
            fold = int(row['fold'])
        except ValueError as exc:
            raise ReadinessError('invalid outer fold') from exc
        key = (row['source'], fold, row['policy'])
        require(row['source'] in PROFILES and fold in range(5)
                and row['policy'] in POLICIES and row['method'] in METHODS,
                'unrecognized original model choice')
        require(row['policy'] == 'all' or
                row['method'].startswith(row['policy'] + '__'),
                'policy feature family mismatch')
        require(key not in found, 'duplicate development model choice')
        found.add(key)
        if row['policy'] == 'all':
            primary_methods.add(row['method'])
    expected = {(p, fold, policy) for p in PROFILES
                for fold in range(5) for policy in POLICIES}
    require(found == expected, 'incomplete v11 development selections')
    require(legacy.get('training_source') == 'NC2023 brand1'
            and legacy.get('calibration_source') == 'NC2023 brand3'
            and legacy.get('model') == 'extra_trees'
            and legacy.get('source_test_metrics_seen') is False,
            'legacy transfer artifact metadata no longer interpretable')
    # This study wrote distinct fitted models across outer folds, but did not
    # publish a standalone all-development fitted v11 model and frozen normal
    # calibration/threshold with documented test-time input handling.
    return {
        'status': 'DEVELOPMENT_REPLAY_AUDITED_FINAL_FREEZE_MISSING',
        'v11_development_evidence_verified': True,
        'v11_fold_policy_selections': len(found),
        'v11_distinct_primary_selected_methods': len(primary_methods),
        'old_joblib_is_v11_external_model': False,
        'external_frozen_model_artifact_verified': False,
        'external_preprocessing_and_calibration_frozen': False,
        'independent_external_evs_scored': 0,
        'independent_battery_ev_validation_passed': False,
        'do_not_consume_as_external_pass': True,
        'blockers': [
            'v11 saved outer-fold models/choices do not constitute one final all-development model',
            'no signed final v11 model + feature/preprocessor/scaler + calibration threshold bundle',
            'no independent nonoverlapping target EV cohort scored under a frozen protocol',
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--battery-dir', type=Path, default=BATTERY)
    parser.add_argument('--require-ready', action='store_true',
                        help='Return nonzero while standalone external-v11 model is absent')
    args = parser.parse_args(argv)
    try:
        result = evaluate(args.battery_dir)
    except (ReadinessError, OSError, KeyError, TypeError, UnicodeError,
            ValueError, json.JSONDecodeError) as exc:
        result = {'status': 'FAILED_CLOSED', 'do_not_consume_as_external_pass': True,
                  'error_type': type(exc).__name__, 'independent_battery_ev_validation_passed': False}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['status'] == 'DEVELOPMENT_REPLAY_AUDITED_FINAL_FREEZE_MISSING' and not args.require_ready else 2


if __name__ == '__main__':
    raise SystemExit(main())
