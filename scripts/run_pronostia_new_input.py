"""Motor-B source-bound PRONOSTIA completed-record new-input inference.

Uses only published, independently SHA-pinned LABORATORY bearing features,
original held-out test bearing roles and frozen B_fold model objects.
No future vibration target, RUL, field EV, raw 25600Hz waveform or refitting.
"""
import argparse
import csv
import hashlib
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'components/motor/scripts')]
from motor_runtime import PronostiaForecastRuntime, CARDS, BASE_B
from run_motor_new_input import (
    ORIGINAL_ZIP_SHA, MotorNewInputError, require, sha, sha_file,
    safe_zip, verified_member
)

SCHEMA = 'healthcar.g5_motor_pronostia_completed_features.v1'
SOURCE_TABLE = 'results/full_ingestion/pronostia_features.csv'
META = ('bearing_id','record_index','condition_id','source_file',
        'source_blob_sha','elapsed_s')
INPUT_FEATURES = (*BASE_B, 'rpm', 'force_n')
COLUMNS = (*META,*INPUT_FEATURES)
MAX_INPUT_BYTES = 3_000_000
MAX_SOURCE_BYTES = 4_000_000
MAX_MODEL_BYTES = 24_000_000
MAX_RECORDS = 3000


def fold_of_bearing(bearing):
    require(isinstance(bearing,str) and len(bearing)<80, 'invalid source bearing')
    options=[i for i,roles in enumerate(CARDS[1]['split'],1)
             if bearing in roles['test']]
    require(len(options)==1, 'unknown/nonunique held-out PRONOSTIA bearing')
    return options[0]


def archived_features(archive):
    with safe_zip(archive) as z:
        evidence=json.loads(z.read('HealthCar_Motor/EVIDENCE_SHA256.json'))
        data=verified_member(z,SOURCE_TABLE,evidence,MAX_SOURCE_BYTES)
    source=pd.read_csv(BytesIO(data))
    require(len(source)==7532 and
            set(COLUMNS).issubset(source.columns) and
            len(source.drop_duplicates(['bearing_id','source_file']))==len(source),
            'unexpected original PRONOSTIA feature table')
    return source,sha(data),evidence


def original_model(archive,fold):
    require(type(fold) is int and fold in range(1,7),
            'unsupported Motor-B frozen fold')
    with safe_zip(archive) as z:
        evidence=json.loads(z.read('HealthCar_Motor/EVIDENCE_SHA256.json'))
        model_name=f'results/models/B_fold{fold}.joblib'
        raw=verified_member(z,model_name,evidence,MAX_MODEL_BYTES)
    # joblib pickle can execute code. Only deserialize the original whole-ZIP
    # SHA-verified, member evidence SHA-verified research model objects.
    try:
        artifact=joblib.load(BytesIO(raw))
    except Exception as exc:
        raise MotorNewInputError('trusted original PRONOSTIA model cannot load') from exc
    require(isinstance(artifact,dict), 'invalid original Motor-B model shape')
    return artifact,sha(raw)


def make_manifest(bearing,source_hash,input_hash,model_hash):
    fold=fold_of_bearing(bearing)
    return {
        'schema_version':SCHEMA,
        'task':'future_vibration_indicator',
        'source_scope':'PRONOSTIA_accelerated_laboratory_bearing',
        'bearing_id':bearing,
        'asset_id':'PRONOSTIA_'+bearing,
        'heldout_model_fold':fold,
        'model_member':f'results/models/B_fold{fold}.joblib',
        'frozen_model_member_sha256':model_hash,
        'source_feature_table_sha256':source_hash,
        'original_motor_package_sha256':ORIGINAL_ZIP_SHA,
        'input_sha256':input_hash,
        'clock':'test_elapsed_seconds',
        'horizon_seconds':300,
        'input_kind':'causal_completed_vibration_features_no_future_targets',
    }


def verify_manifest(data,source_hash,evidence):
    require(isinstance(data,dict) and set(data)==set(make_manifest('Bearing1_1','a'*64,'b'*64,'c'*64)),
            'unexpected PRONOSTIA manifest keys')
    bearing=data.get('bearing_id')
    fold=fold_of_bearing(bearing)
    member=f'results/models/B_fold{fold}.joblib'
    expected=make_manifest(bearing,source_hash,data.get('input_sha256'),
                           evidence.get(member))
    require(data==expected and isinstance(data['input_sha256'],str) and
            len(data['input_sha256'])==64 and
            all(c in '0123456789abcdef' for c in data['input_sha256']),
            'PRONOSTIA task/source/model/clock/horizon manifest mismatch')
    return data


def ordered_bearing_rows(source,bearing):
    selected=source[source.bearing_id==bearing].copy()
    require(not selected.empty,'unknown source bearing rows')
    selected=selected.sort_values(['elapsed_s','record_index'],kind='stable')
    require(selected.source_file.is_unique,'duplicate original source record IDs')
    return selected.to_dict('records')


def validate_feature_csv(raw,manifest,source):
    require(0<len(raw)<=MAX_INPUT_BYTES,'empty/oversized PRONOSTIA CSV')
    require(sha(raw)==manifest['input_sha256'],
            'input CSV SHA-256 changed after declared manifest')
    try:
        reader=csv.DictReader(StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        require(reader.fieldnames==list(COLUMNS),
                'expected exactly label-free source feature columns')
        data=list(reader)
    except (UnicodeError,csv.Error) as exc:
        raise MotorNewInputError('invalid PRONOSTIA CSV encoding/shape') from exc
    originals=ordered_bearing_rows(source,manifest['bearing_id'])
    require(0<len(data)<=min(len(originals),MAX_RECORDS),
            'empty, oversized or unknown original bearing history')
    # Allow only complete *original chronological prefixes*, not cherry-picked
    # future segments or artificially selected records with leaked target data.
    checked=[]
    for i,(received,published) in enumerate(zip(data,originals),1):
        require(None not in received and all(x is not None for x in received.values()),
                'malformed PRONOSTIA completed feature record')
        for key in META:
            if key in ('elapsed_s','record_index','condition_id'):
                try:
                    actual=float(received[key]);original=float(published[key])
                except (ValueError,TypeError) as exc:
                    raise MotorNewInputError('invalid source time/index/condition') from exc
                require(math.isfinite(actual) and math.isclose(actual,original,rel_tol=0,abs_tol=1e-9),
                        'source prefix time/index/condition changed at row '+str(i))
            else:
                require(received[key]==str(published[key]),
                        'source prefix bearing/member/blob identity mismatch at row '+str(i))
        features={}
        for key in INPUT_FEATURES:
            try:
                value=float(received[key]);expected=float(published[key])
            except (TypeError,ValueError) as exc:
                raise MotorNewInputError('invalid source feature '+key) from exc
            require(math.isfinite(value) and math.isfinite(expected) and
                    math.isclose(value,expected,rel_tol=1e-12,abs_tol=1e-9),
                    'completed source feature differs: '+key)
            features[key]=value
        checked.append(dict(
            bearing_id=manifest['bearing_id'],
            asset_id=manifest['asset_id'],
            source_file=received['source_file'],
            elapsed_s=float(received['elapsed_s']),
            **features))
    return checked


def load_input(manifest_path,input_path,archive):
    manifest_path,input_path=Path(manifest_path),Path(input_path)
    require(manifest_path.is_file() and not manifest_path.is_symlink() and
            0<manifest_path.stat().st_size<32768,'missing/unsafe PRONOSTIA manifest')
    require(input_path.is_file() and not input_path.is_symlink() and
            0<input_path.stat().st_size<=MAX_INPUT_BYTES,'missing/unsafe PRONOSTIA input')
    try:
        data=json.loads(manifest_path.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError) as exc:
        raise MotorNewInputError('invalid PRONOSTIA JSON manifest') from exc
    source,source_hash,evidence=archived_features(archive)
    declaration=verify_manifest(data,source_hash,evidence)
    rows=validate_feature_csv(input_path.read_bytes(),declaration,source)
    return declaration,rows


def run(manifest,input_csv,archive,output_dir,*,model_loader=original_model):
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'PRONOSTIA output must be a fresh directory')
    declaration,rows=load_input(manifest,input_csv,archive)
    artifact,modelhash=model_loader(archive,declaration['heldout_model_fold'])
    require(modelhash==declaration['frozen_model_member_sha256'],
            'loaded frozen Motor-B model SHA-256 differs')
    try:
        runtime=PronostiaForecastRuntime(
            bearing_id=declaration['bearing_id'],artifact=artifact)
        events=[runtime.step(row) for row in rows]
    except Exception as exc:
        raise MotorNewInputError('frozen Motor-B inference failed; no output accepted') from exc
    require(all(event['task']=='future_vibration_indicator' and
                event['identity']['asset_id']==declaration['asset_id'] and
                event['identity']['source_id']==row['source_file'] and
                event['scope']['fully_integrated'] is False and
                event['physical_failure_probability'] is None
                for event,row in zip(events,rows)),
            'unexpected forecast source identity or physical-fault interpretation')
    encoded=''.join(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n'
                    for x in events).encode('utf-8')
    report={
        'schema_version':'healthcar.g5_motor_pronostia_new_input_result.v1',
        'status':'passed','task':'future_vibration_indicator',
        'bearing_id':declaration['bearing_id'],
        'records':len(events),
        'available':sum(x['status']=='available' for x in events),
        'unavailable':sum(x['status']=='unavailable' for x in events),
        'source_csv_sha256_verified':declaration['input_sha256'],
        'original_source_table_sha256_verified':declaration['source_feature_table_sha256'],
        'original_motor_zip_sha256_verified':ORIGINAL_ZIP_SHA,
        'original_frozen_model_sha256_verified':modelhash,
        'result_jsonl_sha256':sha(encoded),
        'raw_waveforms_independently_reprocessed':False,
        'source_bearing_is_road_EV_motor':False,
        'future_vibration_truth_as_input':False,
        'physically_validated_EV_failure_probability':False,
        'g5_full_acceptance':False,
        'g6_independent_ev_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'pronostia_new_input_results.jsonl').open('xb') as f:
            f.write(encoded)
        (output/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'summary.json').write_text(json.dumps(
            {'status':'failed','do_not_consume':True})+'\n',encoding='utf-8')
        raise
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--original-motor-zip',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args(argv)
    try:
        answer=run(a.manifest,a.input,a.original_motor_zip,a.output_dir)
    except (MotorNewInputError,OSError,ValueError,TypeError) as exc:
        print('PRONOSTIA NEW INPUT BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(answer,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
