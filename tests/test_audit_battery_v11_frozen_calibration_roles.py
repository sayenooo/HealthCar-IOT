"""Adversarial contract tests; synthetic rows never count as EV validation."""
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/audit_battery_v11_frozen_calibration_roles.py'
spec = importlib.util.spec_from_file_location('battery_role_source', SCRIPT)
roles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(roles)


def fixture(tmp_path, monkeypatch):
    base = tmp_path / roles.BATTERY
    (base / 'data/processed').mkdir(parents=True)
    (base / 'protocols').mkdir(parents=True)
    hashes = {}
    id_hashes = {}
    records = []
    for i, profile in enumerate(roles.PROFILES):
        count, positives = roles.ORIGINAL_COUNT[profile]
        cars = list(range(1000 + 400 * i, 1000 + 400 * i + count))
        file = base / f'data/processed/{profile}_vehicle_features.csv'
        with file.open('w', newline='') as fp:
            writer = csv.writer(fp)
            writer.writerow(['car', 'label'])
            writer.writerows((x, int(j < positives)) for j, x in enumerate(cars))
        hashes[f'data/processed/{profile}_vehicle_features.csv'] = roles.file_sha(file)
        normals = np.array(cars[positives:], dtype=np.int64)
        np.random.default_rng(roles.SEED + i).shuffle(normals)
        n = max(9, math.ceil(.35 * len(normals)))
        cal = sorted(map(int, normals[:n]))
        train = sorted(set(cars) - set(cal))
        id_hashes[profile] = roles.digest_ids(cal)
        records.append({'profile': profile,
                        'training_car_ids': train,
                        'normal_calibration_car_ids': cal,
                        'normal_calibration_evs': len(cal),
                        'training_evs': len(train),
                        'training_positive_evs': positives,
                        'training_normal_evs': len(train)-positives})
    (base / 'protocols/feature_augmentation_v11_freeze.json').write_text(
        json.dumps({'stage': 'DEVELOPMENT_ONLY', 'hashes': hashes}))
    monkeypatch.setattr(roles, 'ORIGINAL_SHA256',
                        {p: hashes[f'data/processed/{p}_vehicle_features.csv']
                         for p in roles.PROFILES})
    monkeypatch.setattr(roles, 'CALIBRATION_ID_SHA256', id_hashes)
    mf = tmp_path / 'manifest.json'
    manifest = {'status': 'FITTED_DEVELOPMENT_CANDIDATES_NOT_EXTERNALLY_VALIDATED',
                'independent_physical_ev_fault_validation': False,
                'external_vehicles_scored': 0, 'production_enabled': False,
                'fitted_profiles': records}
    mf.write_text(json.dumps(manifest))
    return tmp_path, mf, records


def test_exact_seeded_original_split_accepts_three_synthetic_sources(tmp_path, monkeypatch):
    repo, mf, _ = fixture(tmp_path, monkeypatch)
    report = roles.evaluate(repo, mf)
    assert [(x['training_vehicles'],x['normal_calibration_vehicles'])
            for x in report['profiles']] == [(139,59),(37,12),(68,32)]
    assert all(x['manifest_cohort_verified'] for x in report['profiles'])
    assert report['independent_EV_fault_validation'] is False


def test_readonly_audit_can_run_before_model_fitting(tmp_path, monkeypatch):
    repo, _, _ = fixture(tmp_path, monkeypatch)
    report = roles.evaluate(repo)
    assert all(x['manifest_cohort_verified'] is False for x in report['profiles'])
    assert report['models_loaded'] is False


def test_swapped_normal_calibration_car_is_rejected_even_with_same_counts(tmp_path, monkeypatch):
    repo, mf, records = fixture(tmp_path, monkeypatch)
    rec = records[1]
    removed = rec['normal_calibration_car_ids'].pop()
    substitute = next(c for c in rec['training_car_ids'] if c > 1400 and c not in rec['normal_calibration_car_ids'])
    rec['normal_calibration_car_ids'].append(substitute)
    rec['normal_calibration_car_ids'].sort()
    rec['training_car_ids'].remove(substitute)
    rec['training_car_ids'].append(removed)
    rec['training_car_ids'].sort()
    mf.write_text(json.dumps({**json.loads(mf.read_text()),'fitted_profiles': records}))
    with pytest.raises(roles.RoleEvidenceError,match='seeded roles'):
        roles.evaluate(repo, mf)


def test_wrong_seed_hash_is_detected_before_any_manifest(tmp_path, monkeypatch):
    repo, _, _ = fixture(tmp_path, monkeypatch)
    hashes = dict(roles.CALIBRATION_ID_SHA256)
    hashes['brand3'] = 'f'*64
    monkeypatch.setattr(roles, 'CALIBRATION_ID_SHA256', hashes)
    with pytest.raises(roles.RoleEvidenceError,match='calibration vehicle IDs differ'):
        roles.evaluate(repo)


def test_modified_frozen_original_csv_rejected_by_sha(tmp_path, monkeypatch):
    repo, _, _ = fixture(tmp_path, monkeypatch)
    path = repo / roles.BATTERY / 'data/processed/brand1_vehicle_features.csv'
    with path.open('a') as fp: fp.write('9999,1\n')
    with pytest.raises(roles.RoleEvidenceError,match='checksum'):
        roles.evaluate(repo)


def test_forged_external_scoring_claim_rejected(tmp_path, monkeypatch):
    repo, mf, _ = fixture(tmp_path, monkeypatch)
    record = json.loads(mf.read_text())
    record['external_vehicles_scored'] = 15
    mf.write_text(json.dumps(record))
    with pytest.raises(roles.RoleEvidenceError,match='independent acceptance'):
        roles.evaluate(repo, mf)


def test_missing_profile_or_duplicate_manifest_blocked(tmp_path, monkeypatch):
    repo, mf, records = fixture(tmp_path, monkeypatch)
    record = json.loads(mf.read_text())
    record['fitted_profiles'] = records[:2] + [records[0]]
    mf.write_text(json.dumps(record))
    with pytest.raises(roles.RoleEvidenceError,match='duplicate fitted'):
        roles.evaluate(repo, mf)


def test_cli_fail_closed_on_missing_source(tmp_path, capsys):
    assert roles.main(['--repo', str(tmp_path)]) == 2
    data = json.loads(capsys.readouterr().out)
    assert data['status'] == 'BLOCKED_ORIGINAL_ROLE_EVIDENCE'
    assert data['independent_EV_fault_validation'] is False
