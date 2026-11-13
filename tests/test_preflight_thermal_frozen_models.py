"""Synthetic frozen-bundle tests; no real ZIP or external data in CI."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import zipfile

import joblib
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import preflight_thermal_frozen_models as checker


def make_synthetic_zip(tmp_path, monkeypatch, *, mutate=None):
    protocol={
        'vehicles':list(checker.VEHICLES),'horizons_seconds':[30,60,120],
        'grid_seconds':10, 'features':'source causal features; no future data',
        'commit':'synthetic-study-commit'
    }
    files={'protocol.json':json.dumps(protocol).encode()}
    for asset in checker.VEHICLES:
        for h in checker.HORIZONS:
            bundle={
                'test_asset':asset,'horizon_s':h,'name':'persistence',
                'features':list(checker.FEATURES),
                'model_version':'thermal-v1','source_commit':protocol['commit'],
                'domain':checker.EXPECTED_DOMAIN,'q90':1.0,'model':None
            }
            if h==10:
                bundle['threshold']=2.0
            member=f'results/models/{asset}_h{h}.joblib'
            if mutate:
                mutate(bundle,member)
            buffer=BytesIO()
            joblib.dump(bundle,buffer)
            files[member]=buffer.getvalue()
    evidence={name:hashlib.sha256(value).hexdigest()
              for name,value in files.items()}
    file=tmp_path/'synthetic-original-models.zip'
    with zipfile.ZipFile(file,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('HealthCar_Thermal/EVIDENCE_SHA256.json',
                   json.dumps(evidence))
        for member,contents in files.items():
            z.writestr('HealthCar_Thermal/'+member,contents)
    monkeypatch.setattr(checker,'EXPECTED_ARCHIVE_SHA',
                        checker.sha256_file(file))
    return file


def test_synthetic_all_sixteen_valid_original_frozen_interfaces(monkeypatch,tmp_path):
    archive=make_synthetic_zip(tmp_path,monkeypatch)
    report=checker.inspect_pinned_models(archive)
    assert report['status']=='passed'
    assert report['original_frozen_model_objects_sha256_verified']==16
    assert report['model_families']=={'persistence':16}
    assert report['model_source_protocol_sha256_verified'] is True
    assert report['historical_source_grid_decoded'] is False
    assert report['actual_original_thermal_source_inference_performed'] is False
    assert report['five_component_g5_accepted'] is False


def test_altered_whole_zip_refused_before_unsafe_joblib(monkeypatch,tmp_path):
    archive=make_synthetic_zip(tmp_path,monkeypatch)
    archive.write_bytes(archive.read_bytes()+b'modified')
    with pytest.raises(checker.FrozenThermalError,match='entire original Thermal archive'):
        checker.inspect_pinned_models(archive)


@pytest.mark.parametrize('edit,reason',[
    (lambda b,m:b.update(features=['future_temperature']), 'model metadata mismatch'),
    (lambda b,m:b.update(source_commit='fake-second-commit'), 'model metadata mismatch'),
    (lambda b,m:b.update(horizon_s=61), 'model metadata mismatch'),
    (lambda b,m:b.update(q90=-1), 'invalid frozen uncertainty band'),
    (lambda b,m:b.update(name='random_forest_delta'), 'trained estimator does not expose predict'),
])
def test_rehashed_but_malicious_frozen_metadata_rejected(
        monkeypatch,tmp_path,edit,reason):
    def mutate(bundle,member):
        if member=='results/models/CUP2_h10.joblib':
            edit(bundle,member)
    archive=make_synthetic_zip(tmp_path,monkeypatch,mutate=mutate)
    with pytest.raises(checker.FrozenThermalError,match=reason):
        checker.inspect_pinned_models(archive)
