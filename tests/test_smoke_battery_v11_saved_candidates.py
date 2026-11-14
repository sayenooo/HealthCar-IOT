import hashlib
import importlib.util
import json
import sys
import types
from pathlib import Path
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

# Isolate fake verifier ONLY during the loading of a private smoke module;
# never contaminate sys.modules for the other Battery pytest suites.
verified=types.ModuleType('verify_battery_v11_final_candidate')
class CandidateError(ValueError): pass
def file_sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read_json(path):return json.loads(Path(path).read_text())
verified.reattest=lambda output,project: {'status':'READ_ONLY_CANDIDATE_BYTES_REATTESTED_NOT_EXTERNAL_VALIDATION'}
verified.CandidateError=CandidateError
verified.sha=file_sha
verified.read_json=read_json
scorer=types.ModuleType('score_battery_v11_candidate')
scorer.RESPONSE_NAMES=[f'{t}_{p}' for t in ['voltage_delta','temperature_delta','voltage_spread','temperature_spread'] for p in ['median','q90','tail10']]
script=Path(__file__).resolve().parents[1]/'scripts/smoke_battery_v11_saved_candidates.py'
spec=importlib.util.spec_from_file_location('isolated_battery_v11_smoke_test_module',script)
smoke=importlib.util.module_from_spec(spec)
with patch.dict(sys.modules,{'verify_battery_v11_final_candidate':verified,
                             'score_battery_v11_candidate':scorer}):
    spec.loader.exec_module(smoke)


def make_fixture(tmp_path):
    r=np.random.default_rng(42)
    project=tmp_path/'project'
    processed=project/'components/battery/ev_validation/data/processed'
    processed.mkdir(parents=True)
    names=[f'signal_{j}' for j in range(324)]
    (processed/'vehicle_feature_names.json').write_text(json.dumps(names))
    output=tmp_path/'output';output.mkdir()
    records=[]
    cache=output/'_private_raw_feature_cache';cache.mkdir()
    for k,(profile,group) in enumerate((('brand1','old'),('brand2','response'),('brand3','combined'))):
        n=20;ids=np.arange(1000+k*100,1000+k*100+n)
        old=r.normal(size=(n,324))
        df=pd.DataFrame(old,columns=names);df.insert(0,'car',ids)
        df.to_csv(processed/(profile+'_vehicle_features.csv'),index=False)
        # Match the real fitter, which trains from the original CSV bytes.
        old=pd.read_csv(processed/(profile+'_vehicle_features.csv'))[names].to_numpy(dtype=float)
        train_ids=list(map(int,ids[:10]));cal_ids=list(map(int,ids[10:]))
        dim={'old':324,'response':12,'combined':336}[group]
        tr=r.normal(size=(40,dim));y=np.arange(40)%2
        model=LogisticRegression(max_iter=500,random_state=42).fit(tr,y)
        normal_response=None
        if group!='old':
            num=4*n
            rawx=r.normal(size=(num,6));rawy=r.normal(size=(num,4))
            scale=StandardScaler().fit(np.column_stack((rawx,rawx[:,0]*rawx[:,1],rawx[:,0]**2,rawx[:,1]**2)))
            design=scale.transform(np.column_stack((rawx,rawx[:,0]*rawx[:,1],rawx[:,0]**2,rawx[:,1]**2)))
            ridge=Ridge(alpha=10.).fit(design,rawy)
            normal_response=dict(scaler=scale,ridge=ridge,normal_target_sd=np.ones(4),response_feature_names=scorer.RESPONSE_NAMES)
            with (cache/(profile+'.npz')).open('wb') as stream:
                np.savez_compressed(stream,car=np.repeat(ids,4),X=rawx,Y=rawy,rank=np.arange(num))
            (cache/(profile+'.json')).write_text(json.dumps({'source':profile,'cache_sha256':file_sha(cache/(profile+'.npz'))}))
        method=group+'__logistic'
        # Original normal-only score vector and finite-sample strict cutoff.
        # These are synthetic fixture values, never physical EV validation.
        cs=[]
        for idx,car in enumerate(cal_ids,start=10):
            old_row=old[idx]
            if group=='old':vector=old_row
            else:
                ix=np.flatnonzero(np.repeat(ids,4)==car)
                response=smoke.response_from_verified_cache(normal_response,rawx[ix],rawy[ix])
                vector=response if group=='response' else np.r_[old_row,response]
            cs.append(float(model.predict_proba(vector.reshape(1,-1))[0,1]))
        cs=np.asarray(cs,dtype='<f8')
        threshold=float(np.sort(cs)[int(np.ceil((len(cs)+1)*.9))-1])
        receipt_sha=hashlib.sha256(cs.tobytes()).hexdigest()
        payload=dict(source_profile=profile,method=method,scope='source_profile_development_only_not_external_ev_validated',decision='strict_gt',old_feature_names=names,input_feature_names={'old':names,'response':scorer.RESPONSE_NAMES,'combined':names+scorer.RESPONSE_NAMES}[group],threshold=threshold,model=model,normal_response=normal_response)
        path=output/(profile+'_development_candidate.joblib');joblib.dump(payload,path)
        records.append(dict(profile=profile,method=method,model_filename=path.name,model_sha256=file_sha(path),training_car_ids=train_ids,normal_calibration_car_ids=cal_ids,threshold=threshold,calibration_score_sha256=receipt_sha,normal_calibration_scores=list(map(float,cs))))
    (output/'manifest.json').write_text(json.dumps({'fitted_profiles':records}))
    return output,project,records


def test_all_three_models_execute_6_known_cohort_probes(tmp_path):
    out,project,records=make_fixture(tmp_path)
    result=smoke.smoke(out,project=project,explicit_trusted_local_models=True)
    assert result['model_count_executed']==3
    assert result['known_development_vehicle_probes']==6
    assert all(x['normal_calibration_scores_recomputed']==10 for x in result['profiles'])
    assert all(x['normal_only_threshold_recomputed'] for x in result['profiles'])
    assert result['physical_ev_fault_validation_passed'] is False
    assert result['independent_evs_scored']==0
    assert sum(len(x['probed_known_development_vehicles']) for x in result['profiles'])==6
    for x in result['profiles']:
        assert {y['role'] for y in x['probed_known_development_vehicles']}=={'training','normal_calibration'}
        assert all(0<=y['score']<=1 for y in x['probed_known_development_vehicles'])
    assert (out/'postfit_scoring_smoke.json').exists()


def test_byte_verifier_must_run_before_joblib_loading(tmp_path,monkeypatch):
    out,project,_=make_fixture(tmp_path)
    def reject(*args,**kwargs): raise CandidateError('attestation failed')
    monkeypatch.setattr(smoke,'reattest',reject)
    monkeypatch.setattr(smoke.joblib,'load',lambda *a,**kw:pytest.fail('unverified joblib loaded'))
    with pytest.raises(CandidateError):smoke.smoke(out,project=project,explicit_trusted_local_models=True)
    assert not (out/'postfit_scoring_smoke.json').exists()


def test_explicit_trusted_local_joblib_opt_in_is_mandatory(tmp_path,monkeypatch):
    out,project,_=make_fixture(tmp_path)
    monkeypatch.setattr(smoke.joblib,'load',lambda *a,**kw:pytest.fail('should not deserialize'))
    with pytest.raises(smoke.SmokeError,match='Explicit'):
        smoke.smoke(out,project=project)


def test_repeat_refuses_smoke_receipt_overwrite(tmp_path):
    out,project,_=make_fixture(tmp_path)
    smoke.smoke(out,project=project,explicit_trusted_local_models=True)
    with pytest.raises(smoke.SmokeError,match='already exists'):
        smoke.smoke(out,project=project,explicit_trusted_local_models=True)


def test_tampered_cached_response_bytes_fail_before_predict(tmp_path):
    out,project,_=make_fixture(tmp_path)
    cache=out/'_private_raw_feature_cache/brand2.npz'
    with cache.open('ab') as file:file.write(b'bad')
    with pytest.raises(smoke.SmokeError,match='extractor hash receipt'):
        smoke.smoke(out,project=project,explicit_trusted_local_models=True)
    assert not (out/'postfit_scoring_smoke.json').exists()


def test_model_bundle_wrong_method_rejected(tmp_path):
    out,project,records=make_fixture(tmp_path)
    model=out/records[0]['model_filename']
    payload=joblib.load(model);payload['method']='combined__logistic';joblib.dump(payload,model)
    records[0]['model_sha256']=file_sha(model)
    with pytest.raises(smoke.SmokeError,match='saved model settings'):
        smoke.probe_profile(out,project,records[0])


def test_direct_response_from_verified_cache_matches_formula(tmp_path):
    out,project,rec=make_fixture(tmp_path)
    model=joblib.load(out/'brand2_development_candidate.joblib')
    X,Y=smoke.checked_cache(out,'brand2',rec[1]['training_car_ids'][0])
    got=smoke.response_from_verified_cache(model['normal_response'],X,Y)
    d=np.column_stack((X,X[:,0]*X[:,1],X[:,0]**2,X[:,1]**2))
    tr=model['normal_response'];r=np.abs(Y-tr['ridge'].predict(tr['scaler'].transform(d)))
    expect=[]
    for j in range(4):
        values=r[:,j]
        expect.extend([np.median(values),np.quantile(values,.9),np.sort(values)[-max(1,int(np.ceil(len(values)*.1))):].mean()])
    np.testing.assert_allclose(got,expect,rtol=1e-12,atol=1e-12)


def test_smoke_cli_reports_own_safe_reason_not_independent_pass(tmp_path, monkeypatch, capsys):
    def fail(*a,**kw):
        raise smoke.SmokeError("saved original model changed after verification\nretry")
    monkeypatch.setattr(smoke,"smoke",fail)
    assert smoke.main(["--out",str(tmp_path),"--allow-trusted-local-joblib"])==2
    report=json.loads(capsys.readouterr().out)
    assert report["status"]=="BLOCKED_NOT_EXECUTED_OR_INCOMPLETE"
    assert report["reason"]=="saved original model changed after verification retry"
    assert report["independent_battery_ev_validation"] is False


def test_smoke_cli_untrusted_library_error_message_is_not_disclosed(tmp_path,monkeypatch,capsys):
    def fail(*a,**kw):
        raise ValueError("PRIVATE_NPZ_DATA_SHOULD_NOT_BE_EXPOSED")
    monkeypatch.setattr(smoke,"smoke",fail)
    assert smoke.main(["--out",str(tmp_path),"--allow-trusted-local-joblib"])==2
    report=json.loads(capsys.readouterr().out)
    assert report["reason"] is None
    assert "PRIVATE_NPZ_DATA_SHOULD_NOT_BE_EXPOSED" not in json.dumps(report)



def test_calibration_digest_tampering_fails_closed(tmp_path):
    out,project,records=make_fixture(tmp_path)
    records[1]['calibration_score_sha256']='0'*64
    with pytest.raises(smoke.SmokeError,match='stored calibration score SHA'):
        smoke.probe_profile(out,project,records[1])


def test_recalibration_threshold_change_is_detected(tmp_path):
    out,project,records=make_fixture(tmp_path)
    record=records[0]
    path=out/record['model_filename']
    payload=joblib.load(path)
    payload['threshold']+=.05
    record['threshold']=payload['threshold']
    joblib.dump(payload,path)
    record['model_sha256']=file_sha(path)
    with pytest.raises(smoke.SmokeError,match='decision threshold differs'):
        smoke.probe_profile(out,project,record)


def test_calibration_score_proof_is_required_for_all_three_methods(tmp_path):
    out,project,records=make_fixture(tmp_path)
    for rec in records:
        edited=dict(rec)
        edited.pop('calibration_score_sha256')
        with pytest.raises(smoke.SmokeError,match='stored calibration score SHA'):
            smoke.probe_profile(out,project,edited)


def test_tiny_calibration_probability_float_drift_is_tolerated(tmp_path):
    out,project,records=make_fixture(tmp_path)
    rec=records[0]
    values=rec['normal_calibration_scores']
    idx=int(np.argmin(values))
    values[idx]+=1e-14
    rec['calibration_score_sha256']=hashlib.sha256(
        np.asarray(values,dtype='<f8').tobytes()).hexdigest()
    result=smoke.probe_profile(out,project,rec)
    assert result['normal_only_threshold_recomputed'] is True


def test_material_score_change_rejected_even_with_updated_original_sha(tmp_path):
    out,project,records=make_fixture(tmp_path)
    rec=records[0]
    values=rec['normal_calibration_scores']
    idx=int(np.argmin(values))
    values[idx]=max(0.0,values[idx]-0.05)
    rec['calibration_score_sha256']=hashlib.sha256(
        np.asarray(values,dtype='<f8').tobytes()).hexdigest()
    with pytest.raises(smoke.SmokeError,match='does not reproduce original calibration scores'):
        smoke.probe_profile(out,project,rec)
