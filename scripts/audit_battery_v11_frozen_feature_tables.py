"""Read-only, frozen-hash-bound audit of NC2023 324-feature EV tables.

A passing audit establishes only original processed feature-table identity,
shape and elementary schema/quality. It is NOT independent EV validation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

BASE = Path('components/battery/ev_validation')
PROFILES = {'brand1': (198, 168, 30), 'brand2': (49, 33, 16),
            'brand3': (100, 91, 9)}
META = {'brand1': {'car', 'label', 'published_role', 'snippets_available', 'snippets_sampled'},
        'brand2': {'car', 'label', 'published_role', 'snippets_available', 'snippets_sampled'},
        'brand3': {'car', 'label', 'snippets_sampled'}}
FORBIDDEN = {'car', 'label', 'source', 'timestamp', 'mileage', 'published_role',
             'snippets_available', 'snippets_sampled'}

class FeatureEvidenceError(ValueError):
    pass


def check(condition, reason):
    if not condition:
        raise FeatureEvidenceError(reason)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as fp:
        while chunk := fp.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def audit(root):
    root = Path(root)
    base = root / BASE
    freeze_path = base / 'protocols/feature_augmentation_v11_freeze.json'
    check(freeze_path.is_file() and not freeze_path.is_symlink(),
          'frozen v11 protocol absent or unsafe')
    freeze = json.loads(freeze_path.read_text(encoding='utf-8'))
    check(freeze.get('stage') == 'DEVELOPMENT_ONLY' and
          isinstance(freeze.get('hashes'), dict),
          'frozen source identity cannot be established')
    hashes = freeze['hashes']
    names_path = base / 'data/processed/vehicle_feature_names.json'
    rel_names = 'data/processed/vehicle_feature_names.json'
    check(names_path.is_file() and not names_path.is_symlink() and
          sha(names_path) == hashes.get(rel_names),
          'frozen predictor-name bytes differ from original v11')
    names = json.loads(names_path.read_text(encoding='utf-8'))
    check(isinstance(names, list) and len(names) == 324 and
          all(isinstance(x, str) and x for x in names) and
          len(set(names)) == 324 and not FORBIDDEN.intersection(names),
          'predictor list wrong length, duplicate or contains metadata/labels')
    fingerprints = {}
    results = []
    for profile, (expected, normal, positive) in PROFILES.items():
        rel = f'data/processed/{profile}_vehicle_features.csv'
        path = base / rel
        check(path.is_file() and not path.is_symlink() and sha(path) == hashes.get(rel),
              'frozen profile feature CSV SHA256 mismatch: ' + profile)
        unique_ids = set()
        found = [0, 0]
        minima = [float('inf')] * len(names)
        maxima = [float('-inf')] * len(names)
        count = 0
        with path.open(newline='', encoding='utf-8') as fp:
            reader = csv.DictReader(fp)
            headers = reader.fieldnames or []
            check(len(headers) == len(set(headers)) and
                  set(headers) == META[profile] | set(names) and
                  [x for x in headers if x in set(names)] == names,
                  'frozen profile predictor order/metadata differs: ' + profile)
            for record in reader:
                check(None not in record and all(v is not None for v in record.values()),
                      'malformed CSV row in ' + profile)
                try:
                    vehicle = int(record['car'])
                    label = int(record['label'])
                except (TypeError, ValueError) as exc:
                    raise FeatureEvidenceError('noninteger vehicle or label in ' + profile) from exc
                check(vehicle not in unique_ids and label in (0, 1) and
                      str(vehicle) == record['car'] and str(label) == record['label'],
                      'duplicate vehicle or invalid binary label in ' + profile)
                unique_ids.add(vehicle)
                found[label] += 1
                values = []
                for i, col in enumerate(names):
                    raw = record[col]
                    check(raw != '', 'missing predictor in ' + profile)
                    try:
                        value = float(raw)
                    except (TypeError, ValueError) as exc:
                        raise FeatureEvidenceError('non-numeric predictor in ' + profile) from exc
                    check(math.isfinite(value), 'nonfinite predictor in ' + profile)
                    minima[i] = min(minima[i], value)
                    maxima[i] = max(maxima[i], value)
                    values.append(value)
                key = tuple(values)
                check(key not in fingerprints,
                      'identical predictor vector found in the same or another source profile')
                fingerprints[key] = profile
                count += 1
        check(count == expected and found == [normal, positive],
              'frozen vehicle denominator or positive/negative counts differ: ' + profile)
        constant = [name for i, name in enumerate(names) if minima[i] == maxima[i]]
        results.append({'profile': profile, 'vehicles': count,
                        'normal_vehicles': found[0], 'fault_labeled_vehicles': found[1],
                        'feature_count': len(names), 'duplicate_vehicle_ids': 0,
                        'identical_cross_profile_feature_vectors': 0,
                        'constant_feature_names': constant,
                        'original_csv_sha256': hashes[rel]})
    return {'status': 'FROZEN_PROCESSED_EV_FEATURES_REATTESTED_DEVELOPMENT_ONLY',
            'feature_name_sha256': hashes[rel_names], 'vehicle_count': sum(x['vehicles'] for x in results),
            'features_per_vehicle': len(names), 'source_profiles': results,
            'raw_archive_replay_performed': False,
            'physical_vehicle_nonoverlap_proven': False,
            'independent_fault_validation_passed': False,
            'g5_g6_accepted': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    try:
        result = audit(args.repo)
        exit_code = 0
    except (FeatureEvidenceError, ValueError, OSError, TypeError, KeyError) as exc:
        result = {'status': 'BLOCKED_FROZEN_FEATURE_EVIDENCE',
                  'reason': str(exc)[:220] if type(exc) is FeatureEvidenceError else None,
                  'independent_fault_validation_passed': False}
        exit_code = 2
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
