"""Synthetic adversarial input-table tests; no real independent EV PASS."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/audit_battery_v11_frozen_feature_tables.py'
spec = importlib.util.spec_from_file_location('battery_tables', SOURCE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def fixture(tmp_path):
    base = tmp_path / mod.BASE
    processed = base / 'data/processed'
    processed.mkdir(parents=True)
    names = [f'feature_{i:03d}' for i in range(324)]
    (processed/'vehicle_feature_names.json').write_text(json.dumps(names))
    for k, (profile, (n, normal, positive)) in enumerate(mod.PROFILES.items()):
        path = processed / f'{profile}_vehicle_features.csv'
        meta = sorted(mod.META[profile])
        with path.open('w', newline='') as fp:
            writer = csv.DictWriter(fp, fieldnames=meta + names)
            writer.writeheader()
            for idx in range(n):
                rec = {'car': str(1000 + idx), 'label': str(int(idx >= normal))}
                rec.update({col: str(10) for col in meta if col not in rec})
                rec.update({col: str((k+1)*10000 + idx*350 + i) for i, col in enumerate(names)})
                writer.writerow(rec)
    update_hashes(tmp_path)
    return tmp_path


def update_hashes(root):
    base = root / mod.BASE
    files = ([base/'data/processed/vehicle_feature_names.json'] +
             [base/f'data/processed/{profile}_vehicle_features.csv' for profile in mod.PROFILES])
    freeze = {'stage': 'DEVELOPMENT_ONLY', 'hashes': {
        str(p.relative_to(base)).replace('\\','/'): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in files}}
    target = base/'protocols/feature_augmentation_v11_freeze.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(freeze))


def change_csv(repo, profile, callback, update=True):
    path=repo/mod.BASE/f'data/processed/{profile}_vehicle_features.csv'
    with path.open(newline='') as fp:
        rows=list(csv.reader(fp))
    callback(rows)
    with path.open('w',newline='') as fp:
        csv.writer(fp).writerows(rows)
    if update:update_hashes(repo)


def test_valid_frozen_processed_profile_schema_not_ev_acceptance(tmp_path):
    report=mod.audit(fixture(tmp_path))
    assert report['vehicle_count']==347
    assert report['features_per_vehicle']==324
    assert report['physical_vehicle_nonoverlap_proven'] is False
    assert report['independent_fault_validation_passed'] is False


def test_original_sha_change_fails_even_if_shape_ok(tmp_path):
    repo=fixture(tmp_path)
    change_csv(repo,'brand2',lambda rows: rows[1].__setitem__(-1,'4'),update=False)
    with pytest.raises(mod.FeatureEvidenceError,match='SHA256'):
        mod.audit(repo)


def test_predictor_missing_rejected_even_with_updated_frozen_hash(tmp_path):
    repo=fixture(tmp_path)
    def change(rows):
        for row in rows:row.pop(-1)
    change_csv(repo,'brand2',change)
    with pytest.raises(mod.FeatureEvidenceError,match='predictor order/metadata'):
        mod.audit(repo)


def test_nonfinite_predictor_rejected(tmp_path):
    repo=fixture(tmp_path)
    change_csv(repo,'brand1',lambda rows:rows[1].__setitem__(-1,'NaN'))
    with pytest.raises(mod.FeatureEvidenceError,match='nonfinite'):
        mod.audit(repo)


def test_duplicate_vehicle_ids_rejected(tmp_path):
    repo=fixture(tmp_path)
    def change(rows):
        col=rows[0].index('car');rows[2][col]=rows[1][col]
    change_csv(repo,'brand1',change)
    with pytest.raises(mod.FeatureEvidenceError,match='duplicate vehicle'):
        mod.audit(repo)


def test_identical_vectors_between_profiles_are_rejected(tmp_path):
    repo=fixture(tmp_path)
    one=repo/mod.BASE/'data/processed/brand1_vehicle_features.csv'
    with one.open(newline='') as fp: source=list(csv.DictReader(fp))[0]
    def change(rows):
        for i,name in enumerate(rows[0]):
            if name.startswith('feature_'): rows[1][i]=source[name]
    change_csv(repo,'brand3',change)
    with pytest.raises(mod.FeatureEvidenceError,match='identical predictor vector'):
        mod.audit(repo)


def test_constant_feature_is_reported_not_removed(tmp_path):
    repo=fixture(tmp_path)
    def change(rows):
        col=rows[0].index('feature_010')
        for row in rows[1:]:row[col]='0'
    change_csv(repo,'brand3',change)
    report=mod.audit(repo)
    assert 'feature_010' in report['source_profiles'][2]['constant_feature_names']


def test_labels_cannot_be_in_feature_name_list(tmp_path):
    repo=fixture(tmp_path)
    feature_path=repo/mod.BASE/'data/processed/vehicle_feature_names.json'
    names=json.loads(feature_path.read_text());names[1]='label'
    feature_path.write_text(json.dumps(names));update_hashes(repo)
    with pytest.raises(mod.FeatureEvidenceError,match='metadata/labels'):
        mod.audit(repo)


def test_failed_cli_never_reports_ev_pass(tmp_path,capsys):
    assert mod.main(['--repo',str(tmp_path)])==2
    data=json.loads(capsys.readouterr().out)
    assert data['independent_fault_validation_passed'] is False


def test_brand1_constant_one_is_reported(tmp_path):
    # Regression: original SHA-pinned brand1 has median__volt__std == 1.0
    # for all 198 vehicles; audit must never omit constant-valued 1.0 columns.
    repo = fixture(tmp_path)
    def change(rows):
        col = rows[0].index('feature_010')
        for row in rows[1:]:
            row[col] = '1.0'
    change_csv(repo, 'brand1', change)
    report = mod.audit(repo)
    assert 'feature_010' in report['source_profiles'][0]['constant_feature_names']
    assert report['independent_fault_validation_passed'] is False
