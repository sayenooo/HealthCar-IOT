"""Fast, read-only comparison of all original Thermal research model predictions.

Historical source-label-eligible numerical *replay* only. Does NOT execute the
new source-aware four-result-per-snapshot adapter or prove original G5 12/12.
Use the original pinned research ZIP and a new destination for aggregate JSON.
"""
import argparse
from io import BytesIO
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from zipfile import ZipFile

import joblib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from read_pinned_thermal_grid import decode_pinned_grid, GRID_SHA

ZIP_SHA='6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4'
SOURCE_SCRIPT_SHA='3057cdbd27c5d60611d0ec2a4e7b45def5194d50dd31af0a45e64dc503c9900b'
ARCHIVE_ROOT='HealthCar_Thermal/'
VEHICLES=('CUP2','CUP3','CUP4','CUP5')
HORIZONS=(10,30,60,120)
FEATURES=('temp','slope','stator','speed','ambient','aux','air_delta','motor_delta')
EXPECTED_HORIZON_COUNTS={10:51709,30:46704,60:40227,120:30568}


class FrozenSourceReplayError(ValueError):
    """Missing original source, invalid model or mismatched frozen reference."""


def require(ok,reason):
    if not ok:
        raise FrozenSourceReplayError(reason)


def file_sha256(path):
    hasher=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for blob in iter(lambda:stream.read(1<<20),b''):
            hasher.update(blob)
    return hasher.hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_member(z,relative,evidence,cap):
    name=ARCHIVE_ROOT+relative
    require(z.namelist().count(name)==1,'missing/duplicated original member: '+relative)
    metadata=z.getinfo(name)
    require(0<metadata.file_size<=cap,'unexpected original source member size: '+relative)
    value=z.read(name)
    require(sha(value)==evidence.get(relative),
            'frozen source SHA mismatch: '+relative)
    return value


def causal_features(grid):
    """Original approved historical source formula from SHA-verified run_thermal.py."""
    g=grid.sort_values(['session_id','time']).copy()
    by=g.groupby('session_id',sort=False)
    g['slope']=(g.temp-by.temp.shift(3))/30
    g['air_delta']=g.temp-g.ambient
    g['motor_delta']=g.stator-g.temp
    good=by.temp.transform(lambda column:column.notna().rolling(4).sum().eq(4))
    g.loc[~good,'slope']=np.nan
    return g


def eligible_source_rows(grid):
    """No source future target is ever passed to a model; only eligibility."""
    base=causal_features(grid)
    by=base.groupby('session_id',sort=False)
    outputs=[]
    for horizon in HORIZONS:
        lag=horizon//10
        allowed=np.ones(len(base),dtype=bool)
        for offset in range(lag+1):
            allowed &= by.temp.shift(-offset).notna().to_numpy()
        source_target_time=by.temp_source_time.shift(-lag)
        allowed &= (source_target_time>base.time).fillna(False).to_numpy()
        allowed &= base[list(FEATURES)].notna().all(axis=1).to_numpy()
        slice_=base.loc[allowed,['asset_id','session_id','time',*FEATURES]].copy()
        require(len(slice_)==EXPECTED_HORIZON_COUNTS[horizon],
                'original frozen protocol eligibility count differs at horizon '+str(horizon))
        slice_['horizon_s']=horizon
        outputs.append(slice_)
    combined=pd.concat(outputs,ignore_index=True)
    # Each original horizon must match its pinned count; total is their sum.
    # This also allows deliberately smaller synthetic source fixtures in tests
    # without weakening any per-horizon original-source count assertion.
    require(len(combined)==sum(EXPECTED_HORIZON_COUNTS.values()),
            'incomplete original source-label-eligible experiment')
    return combined


def frozen_predict(bundle,window,h):
    name=bundle['name']
    if name=='persistence':
        return window.temp.to_numpy(float)
    if name=='linear_trend_30s':
        return (window.temp+h*window.slope).to_numpy(float)
    require(name in ('ridge_delta','random_forest_delta'),
            'unsupported original frozen model family')
    model=bundle.get('model')
    require(callable(getattr(model,'predict',None)),
            'missing frozen original model prediction interface')
    return window.temp.to_numpy(float)+model.predict(window[list(FEATURES)].to_numpy(float))


def replay(archive):
    start=time.monotonic()
    archive=Path(archive).resolve()
    require(archive.is_file() and not archive.is_symlink()
            and file_sha256(archive)==ZIP_SHA,
            'original Thermal ZIP not approved by immutable SHA-256')
    with ZipFile(archive) as z:
        evidence=json.loads(z.read(ARCHIVE_ROOT+'EVIDENCE_SHA256.json'))
        original_code=source_member(z,'scripts/run_thermal.py',evidence,40000)
        require(sha(original_code)==SOURCE_SCRIPT_SHA,
                'original historical model code no longer matches pinned version')
        grid_bytes=source_member(
            z,'data/processed/thermal_grid_10s.parquet',evidence,20000000)
        require(sha(grid_bytes)==GRID_SHA,'original grid SHA mismatch')
        # Prefer supported standard engine; only the immutable original source
        # can fall back to special-purpose Snappy/dictionary/RLE decoder.
        try:
            grid=pd.read_parquet(BytesIO(grid_bytes))
            reader='standard_parquet'
        except ImportError:
            grid=decode_pinned_grid(grid_bytes)
            reader='strict_sha_pinned_original_grid_snappy_thrift'
        require(len(grid)==90579 and grid.session_id.nunique()==1683,
                'original CUPRA grid count/source domain changed')
        prepared=eligible_source_rows(grid)
        per_model=[]
        result_frames=[]
        for asset in VEHICLES:
            for h in HORIZONS:
                member=f'results/models/{asset}_h{h}.joblib'
                frozen=source_member(z,member,evidence,35000000)
                # joblib is pickle-backed; NEVER unpickle anything before
                # original archive and individual member SHA authentication.
                bundle=joblib.load(BytesIO(frozen))
                require(bundle['test_asset']==asset and bundle['horizon_s']==h
                        and bundle['features']==list(FEATURES),
                        'frozen model/asset/horizon/feature contract mismatch')
                subset=prepared[(prepared.asset_id==asset)&
                                (prepared.horizon_s==h)]
                predicted=np.asarray(frozen_predict(bundle,subset,h),dtype=float)
                require(len(predicted)==len(subset) and np.isfinite(predicted).all(),
                        'invalid original frozen numeric prediction')
                result_frames.append(pd.DataFrame({
                    'asset_id':asset,'horizon_s':h,
                    'issued_at':subset.time.dt.strftime('%Y-%m-%dT%H:%M:%S'),
                    'prediction':predicted,
                }))
                per_model.append({'asset_id':asset,'horizon_seconds':h,
                                  'model_family':bundle['name'],'records':len(subset),
                                  'original_model_sha256_verified':sha(frozen)})
        current=pd.concat(result_frames,ignore_index=True)
        # Original archived reference is used *only* for after-the-fact scoring.
        name='results/healthcar_thermal_events.jsonl'
        require(z.namelist().count(ARCHIVE_ROOT+name)==1,
                'original archived event reference unavailable')
        require(0<z.getinfo(ARCHIVE_ROOT+name).file_size<180000000,
                'original event reference exceeds safe limits')
        reference_hash=hashlib.sha256()
        reference=[]
        with z.open(ARCHIVE_ROOT+name) as fh:
            for line in fh:
                reference_hash.update(line)
                event=json.loads(line)
                reference.append((
                    event['asset_id'],int(event['horizon_s']),
                    event['issued_at'],float(event['value']),
                ))
        require(reference_hash.hexdigest()==evidence[name],
                'archived Thermal event source reference SHA differs')
    archived=pd.DataFrame(reference,columns=[
        'asset_id','horizon_s','issued_at','archived_value'
    ])
    require(len(archived)==len(current)==169208
            and not archived.duplicated(['asset_id','horizon_s','issued_at']).any()
            and not current.duplicated(['asset_id','horizon_s','issued_at']).any(),
            'original record count/identity uniqueness mismatch')
    paired=current.merge(archived,on=['asset_id','horizon_s','issued_at'],
                         how='outer',validate='one_to_one',indicator=True)
    require(len(paired)==169208 and (paired['_merge']=='both').all(),
            'unmatched original source asset/timestamp/horizon reference')
    errors=np.abs(paired.prediction.to_numpy()-paired.archived_value.to_numpy())
    require(np.isfinite(errors).all() and (errors<=1e-9).all(),
            'original frozen model predictions differ from archived reference')
    by_h=paired.groupby('horizon_s').size().to_dict()
    require(by_h==EXPECTED_HORIZON_COUNTS,'original archived horizon coverage differs')
    return {
        'schema_version':'healthcar.g5_thermal_full_original_numeric_replay.v1',
        'status':'passed',
        'research_only':True,
        'original_zip_sha256_verified':ZIP_SHA,
        'original_grid_sha256_verified':GRID_SHA,
        'historical_source_model_script_sha256_verified':SOURCE_SCRIPT_SHA,
        'reader':reader,
        'source_snapshots':len(grid),
        'source_segments':grid.session_id.nunique(),
        'verified_frozen_model_objects':len(per_model),
        'all_original_reference_predictions_matched':len(paired),
        'eligible_predictions_per_horizon':{str(h):int(n) for h,n in by_h.items()},
        'maximum_absolute_prediction_difference_c':float(errors.max()),
        'per_source_model':per_model,
        'elapsed_wall_seconds':round(time.monotonic()-start,3),
        'original_new_input_adapter_replayed':False,
        'full_five_package_g5_accepted':False,
        'g6_independent_ev_acceptance':False,
        'physical_ev_failure_probability_established':False,
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-thermal-zip',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    if args.output.exists() or not args.output.parent.is_dir():
        parser.error('output must be a new JSON path in existing directory')
    try:
        result=replay(args.original_thermal_zip)
    except (OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        result={'status':'failed','do_not_consume':True,'reason':str(exc),
                'full_five_package_g5_accepted':False}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',
                           encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='per_source_model'},indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
