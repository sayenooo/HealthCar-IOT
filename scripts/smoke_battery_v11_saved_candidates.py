"""Explicit, trusted-local post-fit execution smoke (NOT EV fault validation).

Unlike the independent byte-only verifier, this command loads joblib after
successful reattestation, and only with explicit trusted-local permission.
It probes a training and normal-calibration EV in each of the 3 original
source profiles. Labels must not be used to select models or thresholds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from verify_battery_v11_final_candidate import reattest, CandidateError, sha, read_json
from score_battery_v11_candidate import RESPONSE_NAMES

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ('brand1', 'brand2', 'brand3')


class SmokeError(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise SmokeError(reason)


def response_from_verified_cache(transform, X, Y):
    """Evaluate saved normal-only transform; never fit or read fault labels."""
    need(isinstance(transform, dict) and
         set(transform) == {'scaler','ridge','normal_target_sd','response_feature_names'}
         and transform['response_feature_names'] == RESPONSE_NAMES,
         'invalid saved normal-only response transform')
    x, y = np.asarray(X,dtype=float), np.asarray(Y,dtype=float)
    need(x.ndim==2 and y.ndim==2 and x.shape[1]==6 and y.shape==(len(x),4)
         and len(x)>0 and bool(np.isfinite(x).all()) and bool(np.isfinite(y).all()),
         'invalid precomputed original v10 cache shape or signal values')
    z=np.column_stack((x,x[:,0]*x[:,1],x[:,0]**2,x[:,1]**2))
    sd=np.asarray(transform['normal_target_sd'],dtype=float)
    need(sd.shape==(4,) and bool(np.isfinite(sd).all())
         and bool((sd>=1e-6).all()), 'invalid saved response SD')
    pred=np.asarray(transform['ridge'].predict(transform['scaler'].transform(z)))
    need(pred.shape==y.shape and bool(np.isfinite(pred).all()),
         'unusable saved response transform output')
    v=np.abs(y-pred)/sd
    out=[]
    for j in range(4):
        a=v[:,j]
        out.extend((float(np.median(a)),float(np.quantile(a,.9)),
                    float(np.sort(a)[-max(1,math.ceil(.1*len(a))):].mean())))
    arr=np.asarray(out,dtype=float)
    need(arr.shape==(12,) and bool(np.isfinite(arr).all()),
         'unusable frozen v11 response features')
    return arr


def checked_cache(output, profile, car):
    """Read original extract() NPZ only after checking its saved byte hash."""
    cache=Path(output)/'_private_raw_feature_cache'
    npz=cache/(profile+'.npz')
    metadata=cache/(profile+'.json')
    need(cache.is_dir() and not cache.is_symlink() and
         npz.is_file() and not npz.is_symlink() and
         metadata.is_file() and not metadata.is_symlink(),
         'original read-only response cache missing or unsafe')
    meta=read_json(metadata)
    need(meta.get('source')==profile and meta.get('cache_sha256')==sha(npz),
         'cached raw response differs from extractor hash receipt')
    with np.load(npz,allow_pickle=False) as data:
        need(set(data.files)=={'car','X','Y','rank'},
             'unexpected original response cache fields')
        cars=np.asarray(data['car'])
        X=np.asarray(data['X']); Y=np.asarray(data['Y'])
    need(cars.ndim==1 and X.shape==(len(cars),6)
         and Y.shape==(len(cars),4) and np.issubdtype(cars.dtype,np.integer),
         'original response cache array dimension mismatch')
    selected=np.flatnonzero(cars==car)
    need(len(selected)>0,'requested original EV has no eligible response snippets')
    return X[selected],Y[selected]


def probe_profile(output, project, receipt):
    """Two in-corpus EVs: a training EV and a normal calibration EV."""
    profile=receipt['profile']
    method=receipt['method']
    need(profile in PROFILES and method.split('__')[0] in ('old','response','combined'),
         'unexpected original source/method')
    path=Path(output)/receipt['model_filename']
    need(path.is_file() and not path.is_symlink()
         and sha(path)==receipt['model_sha256'],
         'saved original model changed after verification')
    # Security boundary: call ONLY on trusted locally generated joblib files.
    model_data=joblib.load(path)
    names=json.loads((Path(project)/'components/battery/ev_validation'
                      /'data/processed/vehicle_feature_names.json').read_text())
    need(isinstance(model_data,dict) and
         model_data.get('source_profile')==profile and
         model_data.get('method')==method and
         model_data.get('scope')=='source_profile_development_only_not_external_ev_validated'
         and model_data.get('decision')=='strict_gt' and
         model_data.get('old_feature_names')==names and
         model_data.get('threshold')==receipt['threshold'],
         'saved model settings differ from audited training receipt')
    old_csv=(Path(project)/'components/battery/ev_validation/data/processed'
             /(profile+'_vehicle_features.csv'))
    frame=pd.read_csv(old_csv).set_index('car')
    need(len(frame.index)==frame.index.nunique(),
         'duplicate vehicle in original frozen feature table')
    group=method.split('__')[0]
    expected={'old':names,'response':RESPONSE_NAMES,
              'combined':names+RESPONSE_NAMES}[group]
    need(model_data.get('input_feature_names')==expected,
         'saved model predictor order differs from frozen source')
    results=[]
    for role,car in (('training',receipt['training_car_ids'][0]),
                     ('normal_calibration',receipt['normal_calibration_car_ids'][0])):
        need(car in frame.index,'original probe EV absent from source feature table')
        old=frame.loc[car,names].to_numpy(dtype=float)
        need(old.shape==(324,) and bool(np.isfinite(old).all()),
             'original predictor row has nonfinite or missing values')
        if group=='old':
            need(model_data.get('normal_response') is None,
                 'old-only model unexpectedly contains normal response transform')
            vector=old
        else:
            X,Y=checked_cache(output,profile,car)
            response=response_from_verified_cache(model_data.get('normal_response'),X,Y)
            vector=response if group=='response' else np.r_[old,response]
        need(len(vector)==len(expected) and bool(np.isfinite(vector).all()),
             'inference vector dimension or content invalid')
        fitted=model_data.get('model')
        need(fitted is not None and np.array_equal(fitted.classes_,[0,1]),
             'saved model classifier classes inconsistent')
        probability=np.asarray(fitted.predict_proba(vector.reshape(1,-1)),dtype=float)
        need(probability.shape==(1,2) and bool(np.isfinite(probability).all())
             and bool(((probability>=0)&(probability<=1)).all())
             and abs(probability.sum()-1)<1e-6,
             'trained classifier did not return valid binary scores')
        score=float(probability[0,1]); threshold=receipt['threshold']
        need(type(threshold) is float and math.isfinite(threshold),
             'invalid saved normal-only threshold')
        results.append(dict(role=role,vehicle_id=int(car),score=score,
                            review_flag=bool(score>threshold)))
    return {'profile':profile,'method':method,
            'model_sha256':receipt['model_sha256'],
            'probed_known_development_vehicles':results,
            'independent_evs_scored':0,'original_fault_test_labels_used':False,
            'independent_battery_ev_validation':False}


def smoke(output, *, project=ROOT, explicit_trusted_local_models=False):
    need(explicit_trusted_local_models,
         'Explicit --allow-trusted-local-joblib is required; do not load untrusted files')
    # Independent read-only byte verifier must complete BEFORE first joblib.load.
    attestation=reattest(output,project=project)
    need(attestation.get('status') ==
         'READ_ONLY_CANDIDATE_BYTES_REATTESTED_NOT_EXTERNAL_VALIDATION',
         'source-model byte attestation not completed')
    manifest=read_json(Path(output)/'manifest.json')
    receipt=Path(output)/'postfit_scoring_smoke.json'
    need(not receipt.exists() and not receipt.is_symlink(),
         'post-fit execution receipt already exists; refuse overwrite')
    result=[probe_profile(output,project,x) for x in manifest['fitted_profiles']]
    need({x['profile'] for x in result}==set(PROFILES),
         'three source-specific models have not all executed')
    output_data={
        'status':'THREE_TRUSTED_LOCAL_SAVED_CANDIDATES_EXECUTED_DEVELOPMENT_ONLY',
        'byte_attested_before_unpickling':True,
        'model_count_executed':3,
        'known_development_vehicle_probes':6,
        'physical_ev_fault_validation_passed':False,
        'independent_evs_scored':0,
        'g5_g6_acceptance':False,
        'profiles':result,
    }
    receipt.write_text(json.dumps(output_data,indent=2,sort_keys=True,
                                  allow_nan=False)+'\n',encoding='utf-8')
    return output_data


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--project-root',type=Path,default=ROOT)
    p.add_argument('--allow-trusted-local-joblib',action='store_true')
    args=p.parse_args(argv)
    try:
        result=smoke(args.out,project=args.project_root,
                     explicit_trusted_local_models=args.allow_trusted_local_joblib)
    except (SmokeError,CandidateError,ValueError,OSError,KeyError,TypeError) as exc:
        reason=(str(exc).replace("\\r"," ").replace("\\n"," ")[:240]
                if type(exc) is SmokeError else None)
        result={'status':'BLOCKED_NOT_EXECUTED_OR_INCOMPLETE',
                'error_type':type(exc).__name__,'reason':reason,
                'trusted_local_joblib_required':True,
                'independent_battery_ev_validation':False}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result['status'].startswith('THREE_TRUSTED_LOCAL_SAVED') else 2


if __name__=='__main__':
    raise SystemExit(main())
