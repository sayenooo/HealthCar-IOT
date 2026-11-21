"""Replay guardrails plus opt-in execution of the already-trained real models."""
import csv
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import replay_battery_v11_three_models as mod


def never(*args,**kwargs):
    pytest.fail('Forbidden model load or training was reached')


def real_inputs():
    runs=os.environ.get('HEALTHCAR_V11_RUNS')
    raw=os.environ.get('HEALTHCAR_V11_ORIGINALS')
    if not runs or not raw:
        pytest.skip('Set HEALTHCAR_V11_RUNS and HEALTHCAR_V11_ORIGINALS for real saved-model replay')
    runs=Path(runs);raw=Path(raw)
    return {p:runs/p for p in mod.PROFILES},{p:raw for p in ('brand1','brand3')},runs/'triad_manifest.json'


def test_no_trust_no_deserialization(tmp_path,monkeypatch):
    monkeypatch.setattr(mod.joblib,'load',never)
    with pytest.raises(ValueError,match='Explicit trust'):
        mod.run({}, {},tmp_path/'none',tmp_path/'out')
    assert not (tmp_path/'out').exists()


def test_existing_output_is_preserved(tmp_path,monkeypatch):
    monkeypatch.setattr(mod.joblib,'load',never)
    out=tmp_path/'out';out.mkdir();(out/'keep').write_text('keep')
    with pytest.raises(ValueError,match='existing output'):
        mod.run({}, {},tmp_path/'triad',out,trusted_local_models=True)
    assert (out/'keep').read_text()=='keep'


@pytest.mark.parametrize('where',['model','raw','receipt','repository'])
def test_output_cannot_contaminate_inputs(tmp_path,monkeypatch,where):
    models={p:tmp_path/p for p in mod.PROFILES}
    for p in models.values():p.mkdir()
    raw=tmp_path/'raw';raw.mkdir()
    receipts=tmp_path/'receipts';receipts.mkdir()
    parent={'model':models['brand1'],'raw':raw,'receipt':receipts,'repository':ROOT}[where]
    monkeypatch.setattr(mod.joblib,'load',never)
    with pytest.raises(ValueError,match='separate'):
        mod.run(models,{'brand1':raw,'brand3':raw},receipts/'triad.json',parent/'never_write',
                trusted_local_models=True)
    assert not (parent/'never_write').exists()


def test_actual_changed_model_refused_before_any_load(tmp_path,monkeypatch):
    models,raw,triad=real_inputs()
    modified=tmp_path/'brand2';shutil.copytree(models['brand2'],modified)
    with (modified/'brand2_development_candidate.joblib').open('ab') as f:f.write(b'changed')
    models['brand2']=modified
    monkeypatch.setattr(mod.joblib,'load',never)
    with pytest.raises(ValueError):
        mod.run(models,raw,triad,tmp_path/'out',trusted_local_models=True)
    assert not (tmp_path/'out').exists()


def test_actual_347_replay_without_fit_or_false_validation(tmp_path,monkeypatch):
    models,raw,triad=real_inputs()
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.linear_model import LogisticRegression,Ridge
    from sklearn.preprocessing import StandardScaler
    for cls in (ExtraTreesClassifier,LogisticRegression,Ridge,StandardScaler):
        monkeypatch.setattr(cls,'fit',never)
    out=tmp_path/'replay'
    result=mod.run(models,raw,triad,out,trusted_local_models=True)
    assert result['known_development_evs_scored']==347
    assert result['normal_calibration_scores_recomputed']==103
    assert result['model_fits_performed']==0
    assert result['external_evs_scored']==0
    assert result['numerical_boundary_abstentions']>=3
    assert result['battery_ev_validation_passed'] is False
    assert result['historical_nested_development']['failed_profiles']==['brand2','brand3']
    with (out/'development_predictions.csv').open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==len({(r['source'],r['vehicle_id']) for r in rows})==347
    assert 'label' not in rows[0]
    boundary=next(r for r in rows if r['source']=='brand3' and r['vehicle_id']=='454')
    assert boundary['decision_status']=='NUMERICAL_BOUNDARY_ABSTAIN'
    assert boundary['review_flag']==''
    assert sum(r['role']=='normal_calibration' for r in rows)==103
    assert sum(r['role']=='fit' for r in rows)==244
    assert mod.sha(out/'development_predictions.csv')==result['predictions_sha256']
    assert json.loads((out/'run_summary.json').read_text())==result


def test_inference_failure_never_writes_complete_receipt(tmp_path,monkeypatch):
    models,raw,triad=real_inputs()
    def fail(*args,**kwargs):raise ValueError('inference failed')
    monkeypatch.setattr(mod,'replay_profile',fail)
    with pytest.raises(ValueError,match='inference failed'):
        mod.run(models,raw,triad,tmp_path/'out',trusted_local_models=True)
    assert not (tmp_path/'out').exists()
