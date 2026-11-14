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



def full_checked_cache(output, profile):
    """Load each original source array ONCE after checking its byte digest."""
    cache=Path(output)/'_private_raw_feature_cache'
    npz=cache/(profile+'.npz')
    metadata=cache/(profile+'.json')
    need(cache.is_dir() and not cache.is_symlink() and
         npz.is_file() and not npz.is_symlink() and
         metadata.is_file() and not metadata.is_symlink(),
         'original source response cache missing or unsafe')
    meta=read_json(metadata)
    need(meta.get('source')==profile and meta.get('cache_sha256')==sha(npz),
         'cached raw response differs from extractor hash receipt')
    with np.load(npz,allow_pickle=False) as data:
        need(set(data.files)=={'car','X','Y','rank'},
             'unexpected raw cache arrays')
        cars=np.asarray(data['car']);X=np.asarray(data['X']);Y=np.asarray(data['Y'])
    need(cars.ndim==1 and np.issubdtype(cars.dtype,np.integer) and
         X.shape==(len(cars),6) and Y.shape==(len(cars),4),
         'invalid raw response cache array dimensions')
    return cars,X,Y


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
    # Cache is SHA-verified once; never decompress the full NPZ for every EV.
    source_cache=full_checked_cache(output,profile) if group!='old' else None
    fitted=model_data.get('model')
    need(fitted is not None and np.array_equal(fitted.classes_,[0,1]),
         'saved model classifier classes inconsistent')

    def score_car(car):
        need(car in frame.index,'original probe EV absent from source feature table')
        old=frame.loc[car,names].to_numpy(dtype=float)
        need(old.shape==(324,) and bool(np.isfinite(old).all()),
             'original predictor row has nonfinite or missing values')
        if group=='old':
            need(model_data.get('normal_response') is None,
                 'old-only model unexpectedly contains normal response transform')
            vector=old
        else:
            cars,X,Y=source_cache
            match=np.flatnonzero(cars==car)
            need(len(match)>0,'normal calibration EV has no eligible response snippets')
            response=response_from_verified_cache(
                model_data.get('normal_response'),X[match],Y[match])
            vector=response if group=='response' else np.r_[old,response]
        need(len(vector)==len(expected) and bool(np.isfinite(vector).all()),
             'inference vector dimension or content invalid')
        probability=np.asarray(fitted.predict_proba(vector.reshape(1,-1)),dtype=float)
        need(probability.shape==(1,2) and bool(np.isfinite(probability).all())
             and bool(((probability>=0)&(probability<=1)).all())
             and abs(probability.sum()-1)<1e-6,
             'trained classifier did not return valid binary scores')
        return float(probability[0,1])

    threshold=receipt['threshold']
    need(type(threshold) is float and math.isfinite(threshold),
         'invalid saved normal-only threshold')
    results=[]
    for role,car in (('training',receipt['training_car_ids'][0]),
                     ('normal_calibration',receipt['normal_calibration_car_ids'][0])):
        score=score_car(car)
        results.append(dict(role=role,vehicle_id=int(car),score=score,
                            review_flag=bool(score>threshold)))

    # Reproduce the entire original normal-only calibration score vector.
    # No labels are used for selection; the saved threshold is not tuned.
    calibration_ids=receipt['normal_calibration_car_ids']
    need(isinstance(calibration_ids,list) and len(calibration_ids)>=9
         and calibration_ids==sorted(set(calibration_ids))
         and all(type(car) is int for car in calibration_ids),
         'invalid original normal-only calibration receipt')
    score_vector=np.asarray([score_car(car) for car in calibration_ids],dtype='<f8')
    saved_scores=receipt.get('normal_calibration_scores')
    need(isinstance(saved_scores,list) and len(saved_scores)==len(score_vector)
         and all(type(x) is float and math.isfinite(x) and 0<=x<=1
                 for x in saved_scores),
         'original normal-only calibration scores absent or invalid')
    pinned=np.asarray(saved_scores,dtype='<f8')
    actual_sha=hashlib.sha256(pinned.tobytes()).hexdigest()
    need(actual_sha==receipt.get('calibration_score_sha256'),
         'original stored calibration score SHA differs from saved receipt')
    # Recomputed BLAS/sklearn probabilities may differ by last floating bits
    # despite identical models and features; do not require a new byte SHA.
    need(np.allclose(score_vector,pinned,rtol=1e-12,atol=1e-12),
         'saved classifier does not reproduce original calibration scores')
    rank=math.ceil((len(pinned)+1)*.9)
    need(rank<=len(pinned),'original normal calibration rank out of range')
    recomputed_threshold=float(np.sort(pinned)[rank-1])
    need(recomputed_threshold==threshold,
         'saved decision threshold differs from finite-sample normal-only cutoff')
    return {'profile':profile,'method':method,
            'model_sha256':receipt['model_sha256'],
            'probed_known_development_vehicles':results,
            'normal_calibration_scores_recomputed':len(score_vector),
            'calibration_score_sha256_confirmed':True,
            'normal_only_threshold_recomputed':True,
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
        reason=(str(exc).replace("\r"," ").replace("\n"," ")[:240]
                if type(exc) is SmokeError else None)
        result={'status':'BLOCKED_NOT_EXECUTED_OR_INCOMPLETE',
                'error_type':type(exc).__name__,'reason':reason,
                'trusted_local_joblib_required':True,
                'independent_battery_ev_validation':False}
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0 if result['status'].startswith('THREE_TRUSTED_LOCAL_SAVED') else 2


if __name__=='__main__':
    raise SystemExit(main())
