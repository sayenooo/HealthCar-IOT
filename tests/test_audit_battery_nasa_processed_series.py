import csv
import hashlib
import importlib.util
from pathlib import Path
import pytest

SOURCE = Path(__file__).resolve().parents[1] / 'scripts/audit_battery_nasa_processed_series.py'
spec = importlib.util.spec_from_file_location('nasa_source', SOURCE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def make_data(tmp_path):
    p = tmp_path/'capacity.csv'
    with p.open('w', newline='', encoding='utf-8') as stream:
        w = csv.writer(stream)
        w.writerow(mod.COLUMNS)
        for name, number in zip(mod.CELLS, (168,168,168,132)):
            for i in range(1, number+1):
                w.writerow((name, i, 2 - i*.001, mod.SOURCE, mod.CONTEXT))
    return p

def audit_fixture(path):
    return mod.audit(path, expected_sha256=hashlib.sha256(path.read_bytes()).hexdigest())

def mutate(path, action):
    with path.open(newline='', encoding='utf-8') as stream:
        rows = list(csv.reader(stream))
    action(rows)
    with path.open('w', newline='', encoding='utf-8') as stream:
        csv.writer(stream).writerows(rows)

def test_complete_synthetic_source_stays_not_ev_validated(tmp_path):
    report = audit_fixture(make_data(tmp_path))
    assert report['processed_records']==636 and len(report['cells'])==4
    assert report['road_ev_pack_soh_validated'] is False
    assert report['physical_ev_fault_labels_available'] is False
    assert report['cells'][0]['cycles']==168

def test_missing_discharge_index_fails_closed(tmp_path):
    p=make_data(tmp_path);mutate(p,lambda rows: rows.pop(3))
    with pytest.raises(mod.SeriesError):audit_fixture(p)

def test_nonmonotone_capacity_is_allowed_and_counted(tmp_path):
    p=make_data(tmp_path)
    mutate(p,lambda rows:rows.__setitem__(6,['B0005','6','2.5',mod.SOURCE,mod.CONTEXT]))
    report=audit_fixture(p)
    assert report['cells'][0]['capacity_increase_steps']>=1

def test_duplicate_cycle_rejected(tmp_path):
    p=make_data(tmp_path);mutate(p,lambda rows:rows[2].__setitem__(1,'1'))
    with pytest.raises(mod.SeriesError,match='discharge index'):audit_fixture(p)

def test_unknown_lab_context_rejected(tmp_path):
    p=make_data(tmp_path);mutate(p,lambda rows:rows[3].__setitem__(4,'EV pack'))
    with pytest.raises(mod.SeriesError,match='unrecognized'):audit_fixture(p)

def test_nonfinite_capacity_rejected(tmp_path):
    p=make_data(tmp_path);mutate(p,lambda rows:rows[4].__setitem__(2,'nan'))
    with pytest.raises(mod.SeriesError,match='invalid capacity'):audit_fixture(p)

def test_cli_failure_is_not_pass(tmp_path,capsys):
    assert mod.main(['--csv',str(tmp_path/'missing.csv')])==2
    assert 'BLOCKED_SOURCE_NOT_VERIFIED' in capsys.readouterr().out

def test_pinned_processed_csv_refuses_other_bytes(tmp_path):
    p = make_data(tmp_path)
    with pytest.raises(mod.SeriesError, match='SHA256'):
        mod.audit(p)
