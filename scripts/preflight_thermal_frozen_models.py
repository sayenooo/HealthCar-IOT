"""Authenticate and smoke-test all 16 frozen original Thermal models WITHOUT Parquet.

Original research artifacts ONLY. Never deserialize unverified model bytes.
No new data, no raw UDS parsing, no original-model accuracy/EV fault claims.
"""
import argparse
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import platform
import sys
from zipfile import ZipFile, BadZipFile

import joblib
import numpy as np

EXPECTED_ARCHIVE_SHA = '6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4'
ROOT = 'HealthCar_Thermal/'
VEHICLES = ('CUP2','CUP3','CUP4','CUP5')
HORIZONS = (10,30,60,120)
FEATURES = ['temp','slope','stator','speed','ambient','aux','air_delta','motor_delta']
MODEL_FAMILIES = {'persistence','linear_trend_30s','ridge_delta','random_forest_delta'}
EXPECTED_DOMAIN = 'TUM_CUPRA_Born_observed_coolant_inverter_inlet'
MAX_MODEL_BYTES = 35_000_000
MAX_EVIDENCE_BYTES = 100_000
MAX_PROTOCOL_BYTES = 100_000


class FrozenThermalError(ValueError):
    """Original model proof/inference interface validation failed."""


def require(ok, message):
    if not ok:
        raise FrozenThermalError(message)


def sha256_file(file):
    hasher=hashlib.sha256()
    with Path(file).open('rb') as handle:
        for part in iter(lambda:handle.read(1<<20),b''):
            hasher.update(part)
    return hasher.hexdigest()


def read_one(z, member, limit):
    full=ROOT+member
    require(z.namelist().count(full)==1, 'missing/duplicate model source: '+member)
    info=z.getinfo(full)
    require(0<info.file_size<=limit, 'empty/oversized original source: '+member)
    return z.read(full)


def inspect_pinned_models(archive):
    archive=Path(archive).resolve()
    require(archive.is_file() and not archive.is_symlink()
            and sha256_file(archive)==EXPECTED_ARCHIVE_SHA,
            'entire original Thermal archive must match pinned SHA-256')
    found=[]
    with ZipFile(archive) as z:
        evidence=json.loads(read_one(z,'EVIDENCE_SHA256.json',MAX_EVIDENCE_BYTES))
        protocol=json.loads(read_one(z,'protocol.json',MAX_PROTOCOL_BYTES))
        protocol_bytes=read_one(z,'protocol.json',MAX_PROTOCOL_BYTES)
        require(hashlib.sha256(protocol_bytes).hexdigest()==evidence['protocol.json'],
                'frozen model training protocol SHA mismatch')
        require(protocol['vehicles']==list(VEHICLES)
                and protocol['horizons_seconds']==[30,60,120]
                and isinstance(protocol.get('features'),str)
                and 'causal' in protocol['features'].lower()
                and protocol['grid_seconds']==10,
                'original frozen Thermal scientific protocol changed')
        for vehicle in VEHICLES:
            for horizon in HORIZONS:
                member=f'results/models/{vehicle}_h{horizon}.joblib'
                raw=read_one(z,member,MAX_MODEL_BYTES)
                digest=hashlib.sha256(raw).hexdigest()
                require(evidence.get(member)==digest,'frozen member SHA mismatch: '+member)
                # Unsafe pickle loading ONLY after complete ZIP and exact member
                # checks; never accept user-provided alternate model files.
                try:
                    model=joblib.load(BytesIO(raw))
                except Exception as exc:
                    raise FrozenThermalError('verified original model failed to deserialize: '+member) from exc
                require(isinstance(model,dict)
                        and model.get('test_asset')==vehicle
                        and type(model.get('horizon_s')) is int
                        and model['horizon_s']==horizon
                        and model.get('features')==FEATURES
                        and model.get('name') in MODEL_FAMILIES
                        and model.get('model_version')=='thermal-v1'
                        and model.get('domain')==EXPECTED_DOMAIN
                        and model.get('source_commit')==protocol['commit'],
                        'frozen Thermal model metadata mismatch: '+member)
                q90=model.get('q90')
                require(type(q90) in (float,int) and math.isfinite(q90) and q90>=0,
                        'invalid frozen uncertainty band: '+member)
                if horizon==10:
                    threshold=model.get('threshold')
                    require(type(threshold) in (float,int) and
                            math.isfinite(threshold) and threshold>=0,
                            'invalid frozen monitoring threshold: '+member)
                if model['name'] in ('ridge_delta','random_forest_delta'):
                    regressor=model.get('model')
                    require(callable(getattr(regressor,'predict',None)),
                            'original trained estimator does not expose predict: '+member)
                    # This is an artificial non-evaluation input. It verifies
                    # only a compatible frozen estimator inference interface.
                    synthetic=np.array([[32.0,.03,35.0,20.0,21.0,25.0,11.0,3.0]])
                    try:
                        prediction=np.asarray(regressor.predict(synthetic),dtype=float)
                    except Exception as exc:
                        raise FrozenThermalError('frozen model synthetic interface failed: '+member) from exc
                    require(prediction.shape==(1,) and np.isfinite(prediction).all(),
                            'frozen model synthetic prediction nonfinite/wrong shape')
                found.append({'asset_id':vehicle,
                              'horizon_seconds':horizon,
                              'frozen_model_sha256_verified':digest,
                              'model_family':model['name'],
                              'synthetic_model_interface_smoke_passed':True})
    require(len(found)==16 and len({(m['asset_id'],m['horizon_seconds']) for m in found})==16,
            'original sixteen-fold model coverage incomplete')
    families={key:sum(m['model_family']==key for m in found)
              for key in sorted(set(m['model_family'] for m in found))}
    return {
        'schema_version':'healthcar.g5_thermal_frozen_model_interface_preflight.v1',
        'status':'passed',
        'read_only':True,
        'original_zip_sha256_verified':EXPECTED_ARCHIVE_SHA,
        'source_vehicle_count':4,
        'original_frozen_model_objects_sha256_verified':len(found),
        'model_families':families,
        'model_source_protocol_sha256_verified':True,
        'model_feature_schema_verified':True,
        'synthetic_model_predict_interface_passed':True,
        'python_version':platform.python_version(),
        'model_artifact_manifest':found,
        'historical_source_grid_decoded':False,
        'actual_original_thermal_source_inference_performed':False,
        'model_accuracy_on_new_ev_data_measured':False,
        'physical_ev_faults_validated':False,
        'five_component_g5_accepted':False,
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-thermal-zip',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args(argv)
    if args.report.exists() or not args.report.parent.is_dir():
        parser.error('report must be a new file in an existing directory')
    try:
        result=inspect_pinned_models(args.original_thermal_zip)
    except (FrozenThermalError,OSError,ValueError,KeyError,TypeError,BadZipFile) as exc:
        result={'status':'failed','do_not_consume':True,
                'error':str(exc),'five_component_g5_accepted':False}
    args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2,
                                       allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='model_artifact_manifest'},indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
