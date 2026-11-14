"""Synthetic adversarial tests for the read-only Battery v11 final-freeze gate."""
import csv
import importlib.util
import json
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/audit_battery_final_freeze.py'
spec = importlib.util.spec_from_file_location('final_freeze_audit', SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def fixture(tmp_path):
    root = tmp_path / 'battery'
    for rel, data in {
        'scripts/feature_augmentation_v11.py': '# frozen v11\n',
        'data/processed/vehicle_feature_names.json': '[]\n',
    }.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data)
    hashes = {x: audit.sha256_file(root / x) for x in
              ('scripts/feature_augmentation_v11.py',
               'data/processed/vehicle_feature_names.json')}
    p = root / 'protocols/feature_augmentation_v11_freeze.json'
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({'stage': 'DEVELOPMENT_ONLY',
                             'scope': 'All347EVs disclosed development',
                             'hashes': hashes}))
    d = root / audit.V11_REL
    d.mkdir(parents=True)
    rows = []
    for profile in sorted(audit.PROFILES):
        for fold in range(5):
            for policy in sorted(audit.POLICIES):
                rows.append({'source': profile, 'fold': str(fold), 'policy': policy,
                             'method': 'old__et' if policy == 'all'
                                       else policy + '__et'})
    with (d / 'selection.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            'source', 'fold', 'policy', 'method'])
        writer.writeheader()
        writer.writerows(rows)
    (d / 'summary.json').write_text(json.dumps({
        'status': 'NESTED_DEVELOPMENT_ONLY', 'source_evs': 347,
        'primary_policy': 'all', 'independent_final_test': False,
        'full_battery_ev_validation_passed': False,
        'all_profile_primary_gates_met': False}))
    (d / 'EVIDENCE_SHA256.json').write_text(json.dumps({
        name: audit.sha256_file(d / name) for name in ('summary.json', 'selection.csv')}))
    marker = (root / 'models/20261022_brand3_external_transfer'
              / 'selection_locked_before_test.json')
    marker.parent.mkdir(parents=True)
    marker.write_text(json.dumps({
        'training_source': 'NC2023 brand1',
        'calibration_source': 'NC2023 brand3',
        'model': 'extra_trees', 'source_test_metrics_seen': False}))
    return root


def test_valid_development_still_open(tmp_path):
    root = fixture(tmp_path)
    report = audit.evaluate(root)
    assert report['v11_fold_policy_selections'] == 60
    assert report['status'] == 'DEVELOPMENT_REPLAY_AUDITED_FINAL_FREEZE_MISSING'
    assert report['old_joblib_is_v11_external_model'] is False
    assert report['independent_battery_ev_validation_passed'] is False


@pytest.mark.parametrize('field, value', [
    ('independent_final_test', True),
    ('full_battery_ev_validation_passed', True),
    ('all_profile_primary_gates_met', True),
    ('source_evs', 348),
])
def test_forged_development_promotion_rejected(tmp_path, field, value):
    root = fixture(tmp_path)
    path = root / audit.V11_REL / 'summary.json'
    obj = json.loads(path.read_text())
    obj[field] = value
    path.write_text(json.dumps(obj))
    with pytest.raises(audit.ReadinessError):
        audit.evaluate(root)


@pytest.mark.parametrize('filename', [
    'scripts/feature_augmentation_v11.py',
    'data/processed/vehicle_feature_names.json',
])
def test_changed_frozen_source_rejected(tmp_path, filename):
    root = fixture(tmp_path)
    path = root / filename
    path.write_bytes(path.read_bytes() + b'X')
    with pytest.raises(audit.ReadinessError, match='frozen source'):
        audit.evaluate(root)


@pytest.mark.parametrize('problem', ['missing_row', 'duplicate', 'wrong_policy'])
def test_forged_selection_rejected(tmp_path, problem):
    root = fixture(tmp_path)
    path = root / audit.V11_REL / 'selection.csv'
    lines = path.read_text().splitlines()
    if problem == 'missing_row':
        lines.pop()
    elif problem == 'duplicate':
        lines[-1] = lines[-2]
    else:
        lines[-1] = lines[-1].replace('response__et', 'old__et')
    path.write_text('\n'.join(lines) + '\n')
    evidence = root / audit.V11_REL / 'EVIDENCE_SHA256.json'
    obj = json.loads(evidence.read_text())
    obj['selection.csv'] = audit.sha256_file(path)
    evidence.write_text(json.dumps(obj))
    with pytest.raises(audit.ReadinessError):
        audit.evaluate(root)


def test_legacy_model_cannot_be_relabelled(tmp_path):
    root = fixture(tmp_path)
    path = (root / 'models/20261022_brand3_external_transfer'
            / 'selection_locked_before_test.json')
    obj = json.loads(path.read_text())
    obj['training_source'] = 'v11 full'
    path.write_text(json.dumps(obj))
    with pytest.raises(audit.ReadinessError, match='legacy transfer'):
        audit.evaluate(root)


def test_cli_require_ready_returns_blocked(tmp_path, capsys):
    root = fixture(tmp_path)
    assert audit.main(['--battery-dir', str(root), '--require-ready']) == 2
    result = json.loads(capsys.readouterr().out)
    assert result['independent_battery_ev_validation_passed'] is False


def test_cli_audit_returns_zero_without_claiming_pass(tmp_path, capsys):
    root = fixture(tmp_path)
    assert audit.main(['--battery-dir', str(root)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['do_not_consume_as_external_pass'] is True


def test_missing_evidence_fails_closed(tmp_path, capsys):
    root = fixture(tmp_path)
    (root / audit.V11_REL / 'selection.csv').unlink()
    assert audit.main(['--battery-dir', str(root)]) == 2
    assert json.loads(capsys.readouterr().out)['status'] == 'FAILED_CLOSED'
