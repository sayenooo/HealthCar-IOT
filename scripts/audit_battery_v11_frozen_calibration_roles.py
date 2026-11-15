"""Verify frozen development-only normal calibration membership without joblib.

The original v7 roles() algorithm uses NumPy PCG64, so this source audit
requires NumPy but never imports model frameworks or deserializes a binary.
Passing this is NOT a new EV physical-fault validation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np

BATTERY = Path('components/battery/ev_validation')
SEED = 20261114
PROFILES = ('brand1', 'brand2', 'brand3')
ORIGINAL_SHA256 = {
    'brand1': '116e253a9da82722184d2dfe4218c0f2f3ff099fde5086d678f70f5f2051b31c',
    'brand2': '0005b9f74c46a8cde02d92dbaeb6df2b47edc391157b7a1ad81971e861176092',
    'brand3': 'b0e0de8fec41591c064456fb9caae6e9e47ea89a89f7aad66d828a17b72872f5',
}
ORIGINAL_COUNT = {'brand1': (198, 30), 'brand2': (49, 16), 'brand3': (100, 9)}
CALIBRATION_ID_SHA256 = {
    'brand1': '446252799438b54a41cc4d6153d83699eb10d121f89cc44c192deeb9b418cdd3',
    'brand2': '606652997b35be1b3b42dc8ffb9c33731849285a1540f340403011365bb8bfdc',
    'brand3': 'a49b903d07079b725bd94d3c34a2c82b7834749e91e594c884e90d6445d04cc8',
}

class RoleEvidenceError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise RoleEvidenceError(message)


def file_sha(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        while data := handle.read(1024 * 1024):
            h.update(data)
    return h.hexdigest()


def json_file(path):
    require(path.is_file() and not path.is_symlink(), 'original evidence absent or symlinked')
    return json.loads(path.read_text(encoding='utf-8'))


def digest_ids(ids):
    raw = json.dumps(list(map(int, ids)), separators=(',', ':')).encode('ascii')
    return hashlib.sha256(raw).hexdigest()


def evaluate(root, manifest=None):
    root = Path(root)
    base = root / BATTERY
    frozen = json_file(base / 'protocols/feature_augmentation_v11_freeze.json')
    require(frozen.get('stage') == 'DEVELOPMENT_ONLY', 'original v11 stage altered')
    original_hashes = frozen.get('hashes')
    require(isinstance(original_hashes, dict), 'missing original frozen hashes')
    fitted = None
    if manifest is not None:
        m = json_file(Path(manifest))
        require(m.get('status') == 'FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED'
                and m.get('independent_physical_ev_fault_validation') is False
                and m.get('external_vehicles_scored') == 0
                and m.get('production_enabled') is False,
                'manifest falsely claims independent acceptance')
        records = m.get('fitted_profiles')
        require(isinstance(records, list) and len(records) == 3
                and all(isinstance(rec, dict) and rec.get('profile') in PROFILES for rec in records)
                and {rec['profile'] for rec in records} == set(PROFILES),
                'missing or duplicate fitted profiles')
        fitted = {rec['profile']: rec for rec in records}
    result = []
    for index, profile in enumerate(PROFILES):
        path = base / f'data/processed/{profile}_vehicle_features.csv'
        require(path.is_file() and not path.is_symlink(), 'frozen feature source missing')
        sha = file_sha(path)
        require(sha == ORIGINAL_SHA256[profile]
                and original_hashes.get(f'data/processed/{profile}_vehicle_features.csv') == sha,
                'original frozen source checksum mismatch: ' + profile)
        with path.open(newline='', encoding='utf-8') as handle:
            reader = csv.DictReader(handle)
            require({'car', 'label'} <= set(reader.fieldnames or ()),
                    'original source identity/label headers missing')
            try:
                data = [(int(row['car']), int(row['label'])) for row in reader]
            except (ValueError, TypeError) as exc:
                raise RoleEvidenceError('invalid original EV ID/label') from exc
        data.sort(key=lambda row: row[0])
        ids = [x for x, _ in data]
        labels = [y for _, y in data]
        require(len(ids) == ORIGINAL_COUNT[profile][0] and len(set(ids)) == len(ids)
                and set(labels) == {0, 1} and sum(labels) == ORIGINAL_COUNT[profile][1],
                'original EV denominator, label or unique ID violated')
        # Exact v7 develop_profiles_v7.roles() assignment: sorted car CSV
        # order, only normal labels, NumPy default_rng(seed+profile_index).
        normals = np.array([car for car, label in data if label == 0], dtype=np.int64)
        np.random.default_rng(SEED + index).shuffle(normals)
        n = max(9, math.ceil(.35 * len(normals)))
        require(len(normals) - n >= 4, 'insufficient normal fit vehicles')
        cal = sorted(map(int, normals[:n]))
        train = sorted(set(ids) - set(cal))
        cal_sha = digest_ids(cal)
        require(cal_sha == CALIBRATION_ID_SHA256[profile],
                'frozen normal-only calibration vehicle IDs differ: ' + profile)
        if fitted is not None:
            rec = fitted[profile]
            require(rec.get('normal_calibration_car_ids') == cal
                    and rec.get('training_car_ids') == train
                    and rec.get('normal_calibration_evs') == len(cal)
                    and rec.get('training_evs') == len(train)
                    and rec.get('training_positive_evs') == ORIGINAL_COUNT[profile][1]
                    and rec.get('training_normal_evs') == len(train) - ORIGINAL_COUNT[profile][1],
                    'saved calibration receipt does not match frozen seeded roles: ' + profile)
        result.append({'profile': profile, 'development_vehicles': len(ids),
                       'training_vehicles': len(train),
                       'normal_calibration_vehicles': len(cal),
                       'normal_calibration_id_sha256': cal_sha,
                       'source_sha256': sha,
                       'manifest_cohort_verified': fitted is not None})
    return {'status': 'FROZEN_DEVELOPMENT_CALIBRATION_IDS_REATTESTED_NOT_EV_VALIDATION',
            'normal_only_calibration_seed': SEED,
            'profiles': result,
            'models_loaded': False, 'independent_EV_fault_validation': False,
            'full_G5_G6_acceptance': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--manifest', type=Path)
    args = parser.parse_args(argv)
    try:
        result = evaluate(args.repo, args.manifest)
        code = 0
    except (RoleEvidenceError, OSError, ValueError, TypeError, KeyError) as exc:
        result = {'status': 'BLOCKED_ORIGINAL_ROLE_EVIDENCE',
                  'reason': str(exc)[:200] if type(exc) is RoleEvidenceError else None,
                  'independent_EV_fault_validation': False}
        code = 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
