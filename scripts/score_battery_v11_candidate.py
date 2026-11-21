"""Research-only source-profile scoring for *already verified, trusted* v11 bundles.

Input requires old 324 features precomputed under the FROZEN NC2023
feature extractor. Their external origin is NOT validated by this API.
For response/combined views, provide raw (N,128,8) QC-valid source
snippets: volt,current,soc,max_single_volt,min_single_volt,max_temp,
min_temp,timestamp. Never infer labels or auto-select a profile.

No saved-model loading or filesystem access occurs in these pure functions.
"""
from __future__ import annotations
import math
import hashlib
from collections.abc import Mapping
import numpy as np

CHANNELS = ('volt', 'current', 'soc', 'max_single_volt',
            'min_single_volt', 'max_temp', 'min_temp', 'timestamp')
TARGETS = ('voltage_delta', 'temperature_delta',
           'voltage_spread', 'temperature_spread')
POOLS = ('median', 'q90', 'tail10')
RESPONSE_NAMES = [f'{t}_{p}' for t in TARGETS for p in POOLS]
SUPPORTED_METHODS = {f'{v}__{m}' for v in ('old','response','combined')
                     for m in ('et', 'logistic')}

class SourceInputError(ValueError):
    """Refuse malformed/incompatible/unattested-source inputs."""

def require(ok, message):
    if not ok:
        raise SourceInputError(message)

def research_threshold_decision(score, threshold):
    """Keep strict > evidence; abstain when floating precision can flip it.

    The bound matches the pre-existing saved-model replay tolerance
    (atol=rtol=1e-12). It is numerical, not a statistically calibrated
    confidence band, and does not retune the frozen decision threshold.
    """
    require(all(type(x) in (int,float) and math.isfinite(x) and 0<=x<=1
                for x in (score,threshold)), 'invalid decision score or threshold')
    tolerance=1e-12+1e-12*abs(threshold)
    distance=score-threshold
    strict=bool(score>threshold)
    boundary=abs(distance)<=tolerance
    return {'strict_review_flag':strict,
            'review_flag':None if boundary else strict,
            'decision_status':'NUMERICAL_BOUNDARY_ABSTAIN' if boundary else 'DECIDED',
            'distance_to_threshold':float(distance),
            'numerical_tolerance':float(tolerance)}

def check_old_features(value, names):
    """Accept ordered feature values, never silently impute/reorder/recast."""
    require(isinstance(names, list) and len(names) == 324
            and len(set(names)) == 324
            and all(isinstance(n, str) and n for n in names),
            'unrecognized 324-feature schema')
    require(isinstance(value, Mapping) and set(value) == set(names),
            'exact original-feature mapping required')
    require(all(type(value[k]) in (float, int) for k in names),
            'old features must be numeric scalars')
    try:
        arr = np.array([value[k] for k in names], dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SourceInputError('unusable original feature value') from exc
    require(arr.shape == (324,) and bool(np.isfinite(arr).all()),
            'nonfinite original feature')
    return arr

def check_raw_snippets(snippets):
    """Reject missing channels, inverted extrema, invalid timestamps/data."""
    require(isinstance(snippets, (list, np.ndarray)), 'raw snippets required')
    try:
        a = np.asarray(snippets, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise SourceInputError('unusable raw snippet values') from exc
    require(a.ndim == 3 and a.shape[0] >= 1 and a.shape[1:] == (128, 8),
            'expected at least one 128x8 raw snippet')
    require(bool(np.isfinite(a).all()), 'nonfinite raw readings')
    require(bool((np.diff(a[:,:,7],axis=1)>0).all()),
            'timestamp must increase strictly within each snippet')
    require(bool((a[:,:,3]>=a[:,:,4]).all()
                 and (a[:,:,5]>=a[:,:,6]).all()),
            'inverted voltage or temperature extrema')
    return a

def v10_design_from_snippets(snippets):
    """Exactly match the unchanged v10 extractor/design for valid snippets."""
    a=check_raw_snippets(snippets)
    temp=(a[:,:,5]+a[:,:,6])/2
    x=np.column_stack([
        a[:,:,1].mean(axis=1), a[:,:,2].mean(axis=1),
        a[:,:,1].std(axis=1), a[:,-1,2]-a[:,0,2],
        a[:,0,0], temp[:,0]])
    y=np.column_stack([
        a[:,-1,0]-a[:,0,0],temp[:,-1]-temp[:,0],
        (a[:,:,3]-a[:,:,4]).mean(axis=1),
        (a[:,:,5]-a[:,:,6]).mean(axis=1)])
    d=np.column_stack([x,x[:,0]*x[:,1],x[:,0]**2,x[:,1]**2])
    require(d.shape==(len(a),9) and y.shape==(len(a),4)
            and bool(np.isfinite(d).all()) and bool(np.isfinite(y).all()),
            'invalid v10 source response design')
    return d,y

def response_for_vehicle(transform, snippets):
    require(isinstance(transform,dict) and
            set(transform)=={'scaler','ridge','normal_target_sd',
                            'response_feature_names'} and
            transform['response_feature_names']==RESPONSE_NAMES,
            'frozen response transform missing or incompatible')
    sd=np.asarray(transform['normal_target_sd'])
    require(sd.shape==(4,) and bool(np.isfinite(sd).all())
            and bool((sd>=1e-6).all()), 'frozen response scale invalid')
    d,y=v10_design_from_snippets(snippets)
    # These objects must originate from a locally trusted, SHA-reattested
    # model bundle. No untrusted pickle/joblib deserialization here.
    z=transform['scaler'].transform(d)
    pred=transform['ridge'].predict(z)
    require(np.shape(pred)==np.shape(y) and
            bool(np.isfinite(pred).all()),'frozen response prediction invalid')
    residual=np.abs(y-pred)/sd
    result=[]
    for column in range(4):
        v=residual[:,column]
        tail=max(1,math.ceil(.1*len(v)))
        result.extend((float(np.median(v)),float(np.quantile(v,.9)),
                       float(np.sort(v)[-tail:].mean())))
    out=np.asarray(result,dtype=np.float64)
    require(out.shape==(12,) and bool(np.isfinite(out).all()),
            'invalid source response aggregation')
    return out

def frozen_old_features_from_snippets(snippets, feature_names, *, member_names=None):
    """Recompute 324 original NC2023 aggregates, without refitting a model.

    The caller must have a complete, verified source history. When more
    than 256 snippets exist, unique archive member names are mandatory
    to reproduce the historical SHA256-lowest 256-sample reservoir.
    This cannot establish sensor provenance or physical EV independence.
    """
    a=check_raw_snippets(snippets)
    expected_base=[f'{channel}__{stat}' for channel in (
        'volt','current','soc','max_single_volt','min_single_volt',
        'max_temp','min_temp','cell_voltage_spread','temperature_spread')
        for stat in ('mean','std','min','max','q25','median','q75',
                     'first','last','delta','mean_abs_diff','std_diff')]
    expected_names=[f'{pool}__{base}' for pool in ('median','iqr','q90')
                    for base in expected_base]
    require(isinstance(feature_names,list) and feature_names==expected_names,
            '324-feature schema differs from frozen NC2023 feature names')
    if member_names is None:
        require(len(a)<=256,
                'more than 256 snippets require complete named source history')
    else:
        require(isinstance(member_names,(list,tuple)) and
                len(member_names)==len(a) and
                all(isinstance(name,str) and len(name)>0 and '\x00' not in name
                    for name in member_names) and
                len(set(member_names))==len(a),
                'invalid or duplicate source archive member names')
        indexes=sorted(range(len(a)),key=lambda i:
                       (hashlib.sha256(member_names[i].encode('utf-8')).digest(),
                        member_names[i]))[:256]
        a=a[indexes]
    snippets9=np.concatenate([a[:,:,:7],
        (a[:,:,3]-a[:,:,4])[:,:,None],
        (a[:,:,5]-a[:,:,6])[:,:,None]],axis=2)
    quarters=np.quantile(snippets9,[.25,.5,.75],axis=1)
    diffs=np.diff(snippets9,axis=1)
    blocks=[snippets9.mean(axis=1),snippets9.std(axis=1),
            snippets9.min(axis=1),snippets9.max(axis=1),
            quarters[0],quarters[1],quarters[2],
            snippets9[:,0,:],snippets9[:,-1,:],
            snippets9[:,-1,:]-snippets9[:,0,:],
            np.abs(diffs).mean(axis=1),diffs.std(axis=1)]
    samples=np.stack(blocks,axis=2).reshape(len(a),108)
    result=np.r_[np.median(samples,axis=0),
                 np.quantile(samples,.75,axis=0)-np.quantile(samples,.25,axis=0),
                 np.quantile(samples,.9,axis=0)]
    require(result.shape==(324,) and bool(np.isfinite(result).all()),
            'invalid frozen NC2023 324-feature aggregation')
    return {name:float(value) for name,value in zip(expected_names,result)}


def score_research_candidate(payload, *, old_features, snippets=None):
    """One vehicle, one EXPLICIT preselected source profile; never an EV PASS.

    The caller must independently verify model SHA, provenance and profile
    selection and must supply correctly extracted original 324 features.
    This function does not establish those external preconditions.
    """
    require(isinstance(payload,dict) and
            payload.get('scope') ==
            'source_profile_development_only_not_external_ev_validated'
            and payload.get('decision')=='strict_gt',
            'not an explicitly scoped v11 development bundle')
    method=payload.get('method')
    require(payload.get('source_profile') in ('brand1','brand2','brand3'),
            'source profile not explicitly frozen')
    require(method in SUPPORTED_METHODS, 'unknown original v11 model method')
    expected=payload.get('input_feature_names')
    require(isinstance(expected,list) and len(expected)==len(set(expected)),
            'frozen feature order invalid')
    group=method.split('__')[0]
    old_names=payload.get('old_feature_names')
    require(isinstance(old_names,list) and len(old_names)==324
            and len(set(old_names))==324, 'original v11 feature order missing')
    if group=='old':
        require(expected==old_names,'old feature names/order altered')
    elif group=='combined':
        require(expected==old_names+RESPONSE_NAMES,
                'combined feature names/order altered')
    if group=='response':
        require(old_features is None, 'response-only cannot consume old features')
        require(expected==RESPONSE_NAMES,'response names reordered')
        vector=response_for_vehicle(payload.get('normal_response'), snippets)
    else:
        old=check_old_features(old_features, old_names)
        if group=='old':
            require(snippets is None and payload.get('normal_response') is None,
                    'old-only must not consume snippets/response transform')
            vector=old
        else:
            require(expected[324:]==RESPONSE_NAMES,'combined names reordered')
            vector=np.r_[old,response_for_vehicle(payload.get('normal_response'),snippets)]
    require(len(expected)==len(vector),'frozen model feature dimension mismatch')
    value=payload.get('threshold')
    require(type(value) in (float,int) and math.isfinite(value)
            and 0<=value<=1,'invalid normal calibrated threshold')
    model=payload.get('model')
    require(model is not None and np.array_equal(model.classes_, [0,1]),
            'invalid trained binary classifier or class ordering')
    probs=np.asarray(model.predict_proba(vector.reshape(1,-1)),dtype=float)
    require(probs.shape==(1,2) and bool(np.isfinite(probs).all())
            and bool(((probs>=0)&(probs<=1)).all()),
            'invalid calibrated classifier scores')
    raw=float(probs[0,1])
    return {'status':'SOURCE_PROFILE_RESEARCH_SCORE_ONLY_NOT_EV_VALIDATION',
            'method':method,'raw_anomaly_score':raw,
            'normal_only_threshold':float(value),
            **research_threshold_decision(raw,float(value)),
            'score_label_is_physical_fault_probability':False,
            'original_feature_provenance_independently_verified':False,
            'independent_ev_fault_validation_passed':False}


def score_source_vehicle_from_raw(payload, *, snippets, member_names=None):
    """Label-free end-to-end research score from a QC-valid vehicle history.

    The caller is responsible for a trusted model and complete source
    history; this method neither infers fleet profiles nor certifies
    external provenance or physical fault risk.
    """
    require(isinstance(payload,dict) and payload.get('method') in
            SUPPORTED_METHODS,'unrecognized saved source-specific model')
    group=payload['method'].split('__')[0]
    original=(frozen_old_features_from_snippets(
        snippets,payload.get('old_feature_names'),member_names=member_names)
        if group in ('old','combined') else None)
    result=score_research_candidate(
        payload,old_features=original,
        snippets=snippets if group in ('response','combined') else None)
    result['source_raw_feature_calculation']='FROZEN_NC2023_ALGORITHM_ONLY'
    result['complete_source_history_independently_verified']=False
    return result
