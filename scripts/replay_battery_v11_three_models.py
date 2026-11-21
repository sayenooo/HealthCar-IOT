"""All known development EVs, using saved weights only. No external validation."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from verify_battery_v11_three_source_development import attestation, json_receipt, PROFILES
from smoke_battery_v11_saved_candidates import (need, SmokeError, sha, full_checked_cache,
                                               response_from_verified_cache)
from score_battery_v11_candidate import RESPONSE_NAMES, research_threshold_decision
from audit_battery_v11_scientific_readiness import evaluate

ROOT=Path(__file__).resolve().parents[1]

def replay_profile(output, project, receipt):
    """Replay every known EV and compare all saved calibration scores."""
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
    all_rows=[]; decision_drift=[]
    original_cal=dict(zip(calibration_ids,saved_scores))
    fit_ids=set(receipt['training_car_ids'])
    cal_ids=set(calibration_ids)
    need(fit_ids.isdisjoint(cal_ids) and fit_ids|cal_ids==set(frame.index),
         'replay vehicle inventory differs from original receipt')
    for car in sorted(frame.index):
        score=score_car(car)
        decision=research_threshold_decision(score,threshold)
        if car in original_cal and (score>threshold)!=(original_cal[car]>threshold):
            need(decision['decision_status']=='NUMERICAL_BOUNDARY_ABSTAIN',
                 'Calibration decision changed outside floating-point replay tolerance')
            decision_drift.append(dict(vehicle_id=int(car),saved_score=original_cal[car],
                                       replay_score=score,threshold=threshold))
        all_rows.append(dict(source=profile,vehicle_id=int(car),
                             role='fit' if car in fit_ids else 'normal_calibration',
                             score=score,threshold=threshold,
                             **decision))
    return {'rows':all_rows, 'profile':profile,'method':method,
            'raw_strict_decision_drift':decision_drift,
            'model_sha256':receipt['model_sha256'],
            'probed_known_development_vehicles':results,
            'normal_calibration_scores_recomputed':len(score_vector),
            'calibration_score_sha256_confirmed':True,
            'normal_only_threshold_recomputed':True,
            'independent_evs_scored':0,'original_fault_test_labels_used':False,
            'independent_battery_ev_validation':False}


def run(outputs, originals, triad, out, *, trusted_local_models=False):
    need(trusted_local_models, 'Explicit trust in locally generated joblib is required')
    out=Path(out)
    need(not out.exists() and not out.is_symlink(), 'Refuse existing output')
    need(out.parent.is_dir() and not out.parent.is_symlink(), 'Output parent must exist')
    protected=[ROOT,Path(triad).parent,*map(Path,outputs.values()),*map(Path,originals.values())]
    need(all(not out.resolve().is_relative_to(p.resolve()) and
             not p.resolve().is_relative_to(out.resolve()) for p in protected),
         'Output must be separate from models, receipts, originals and repository')
    # Every source and every model must pass BEFORE any joblib deserialization.
    checked=attestation(outputs,originals,triad,verify_only=True)
    need(checked.get('three_partial_models_byte_reverified') is True,
         'Three-model verification did not complete')
    historical=evaluate(ROOT)
    reports=[]; rows=[]
    for profile in PROFILES:
        receipt=json_receipt(Path(outputs[profile])/'manifest.json')
        result=replay_profile(outputs[profile],ROOT,receipt['candidate'])
        rows.extend(result.pop('rows'));reports.append(result)
    need(len(rows)==347 and len({(r['source'],r['vehicle_id']) for r in rows})==347,
         'Incomplete 347-EV development replay')
    need(sum(r['role']=='normal_calibration' for r in rows)==103,
         'Incomplete normal calibration inventory')
    result={
        'schema_version':'healthcar.battery.v11.saved_three_model_replay.v1',
        'status':'RESEARCH_REPLAY_COMPLETE_EXTERNAL_VALIDATION_BLOCKED',
        'python':platform.python_version(),
        'saved_model_count':3,'known_development_evs_scored':347,
        'normal_calibration_scores_recomputed':103,
        'numerical_boundary_abstentions':sum(r['review_flag'] is None for r in rows),
        'strict_decision_drifts':sum(len(r['raw_strict_decision_drift']) for r in reports),
        'decision_guard_sha256':sha(ROOT/'scripts'/'score_battery_v11_candidate.py'),
        'model_fits_performed':0,'thresholds_retuned':False,
        'external_evs_scored':0,'battery_ev_validation_passed':False,
        'g5_full_acceptance':False,'g6_independent_ev_acceptance':False,
        'profiles':reports,'historical_nested_development':historical,
        'historical_metrics_are_from_this_replay':False,
        'triad_sha256':sha(triad),'runner_sha256':sha(__file__),
        'open_requirements':[
            'Compatible physical-EV cohort and verified units/channel mapping',
            'Physical-vehicle nonoverlap with all 347 exposed development EVs',
            'Confirmed fault outcomes and normal controls',
            'Predeclared source-profile mapping and evaluation before label access',
            'Independent per-profile AUC>=0.75, recall>=0.70, FPR<=0.10, AP>prevalence',
        ],
    }
    # Retest bytes after execution; no completed receipt on changed inputs.
    attestation(outputs,originals,triad,verify_only=True)
    out.mkdir(exist_ok=False)
    with (out/'development_predictions.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    result['predictions_sha256']=sha(out/'development_predictions.csv')
    (out/'run_summary.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for p in PROFILES: parser.add_argument('--'+p+'-out',type=Path,required=True)
    parser.add_argument('--originals',type=Path,required=True)
    parser.add_argument('--triad',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--allow-trusted-local-joblib',action='store_true')
    args=parser.parse_args(argv)
    try:
        result=run({p:getattr(args,p+'_out') for p in PROFILES},
                   {p:args.originals for p in ('brand1','brand3')},
                   args.triad,args.out,trusted_local_models=args.allow_trusted_local_joblib)
    except (ValueError,OSError,KeyError,TypeError,AssertionError) as exc:
        print(json.dumps({'status':'REPLAY_BLOCKED','reason':str(exc)[:300],
                          'battery_ev_validation_passed':False}))
        return 2
    print(json.dumps({k:result[k] for k in ('status','known_development_evs_scored',
        'normal_calibration_scores_recomputed','model_fits_performed','battery_ev_validation_passed')},indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())

