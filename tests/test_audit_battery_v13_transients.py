import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import audit_battery_v13_transients as m


def actual():
    path = os.environ.get('HEALTHCAR_V13_RESULT')
    if not path:
        pytest.skip('Set HEALTHCAR_V13_RESULT for actual experiment auditing')
    return Path(path)


def rehash(out, name):
    p = out / 'SHA256.json'; manifest = json.loads(p.read_text())
    manifest[name] = hashlib.sha256((out / name).read_bytes()).hexdigest()
    p.write_text(json.dumps(manifest))


def test_actual_experiment():
    result = m.audit(actual(), os.environ.get('HEALTHCAR_V13_CACHE'))
    assert result['candidate_prediction_rows_checked'] == 4470
    assert result['role_groups_checked'] == 40
    assert result['independent_validation_passed'] is False


def test_changed_decision_rejected_even_with_updated_checksum(tmp_path):
    out = tmp_path / 'results'; shutil.copytree(actual(), out)
    p = out / 'outer_all.csv'; d = pd.read_csv(p, float_precision='round_trip')
    d.loc[0, 'predicted_anomaly'] = 1 - d.loc[0, 'predicted_anomaly']
    d.to_csv(p, index=False); rehash(out, p.name)
    with pytest.raises(ValueError, match='Decision changed'):
        m.audit(out)


def test_outer_vehicle_in_inner_roles_is_rejected(tmp_path):
    out = tmp_path / 'results'; shutil.copytree(actual(), out)
    p = out / 'roles.csv'; d = pd.read_csv(p, float_precision='round_trip')
    q = (d.source == 'brand2') & (d.fold == 0)
    car = d.loc[q & (d.inner == -1) & (d.role == 'evaluation'), 'car'].iloc[0]
    index = d.index[q & (d.inner == 0) & (d.role == 'fit')][0]
    d.loc[index, 'car'] = car
    d.to_csv(p, index=False); rehash(out, p.name)
    with pytest.raises(ValueError, match='Outer EV entered inner'):
        m.audit(out)


def test_false_acceptance_rejected(tmp_path):
    out = tmp_path / 'results'; shutil.copytree(actual(), out)
    p = out / 'summary.json'; d = json.loads(p.read_text())
    d['battery_ev_validation_passed'] = True
    p.write_text(json.dumps(d)); rehash(out, p.name)
    with pytest.raises(ValueError, match='False external validation'):
        m.audit(out)


def test_wrong_normal_fit_limit_membership_rejected(tmp_path):
    out=tmp_path/'results';shutil.copytree(actual(),out)
    p=out/'fitted_limits.json';rows=json.loads(p.read_text())
    rows[0]['normal_fit_ids']=[];p.write_text(json.dumps(rows));rehash(out,p.name)
    with pytest.raises(ValueError,match='FIT membership'):
        m.audit(out)
