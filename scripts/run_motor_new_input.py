"""Source-aware Paderborn completed-feature input -> frozen Motor result.

Historical laboratory bearing records ONLY. The approved Motor ZIP and its
archived published feature table are rehashed; no new vehicle identity or
raw 4-second waveform extraction is claimed. No fitting or threshold tuning.
"""
import argparse
import csv
from datetime import datetime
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
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/motor/scripts')]
from motor_runtime import PaderbornConditionRuntime, A_FEATURES, CARDS

SCHEMA = 'healthcar.g5_motor_paderborn_completed_features.v1'
ORIGINAL_ZIP_SHA = 'd9a4a245bc387fdee7f8dbf9de8e7354742e22177b025b70e79e974dfdd44472'
SOURCE_TABLE = 'results/full_ingestion/paderborn_features.csv'
META = ('bearing_id','condition_id','source_member','source_datetime')
COLUMNS = (*META, *A_FEATURES)
MODEL_PREFIX = 'results/models/'
MAX_INPUT_BYTES, MAX_MANIFEST_BYTES = 2_000_000, 32768
MAX_ARCHIVED_SOURCE_BYTES, MAX_MODEL_BYTES = 3_000_000, 4_000_000


class MotorNewInputError(ValueError):
    """Unsupported Motor source, inconsistent features or failed model."""


def require(ok, why):
    if not ok:
        raise MotorNewInputError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1 << 20), b''):h.update(chunk)
    return h.hexdigest()


def safe_zip(archive):
    archive=Path(archive)
    require(archive.is_file() and not archive.is_symlink() and
            sha_file(archive)==ORIGINAL_ZIP_SHA,
            'original Motor ZIP SHA-256 mismatch/unsafe; refuse model load')
    return ZipFile(archive)


def verified_member(z, name, evidence, cap):
    fullname='HealthCar_Motor/'+name
    require(z.namelist().count(fullname)==1,
            'missing/duplicate original Motor member: '+name)
    info=z.getinfo(fullname)
    require(0<info.file_size<=cap, 'unexpected original Motor file size: '+name)
    data=z.read(fullname)
    require(sha(data)==evidence.get(name), 'original Motor evidence mismatch: '+name)
    return data


def archived_feature_table(archive, evidence=None):
    with safe_zip(archive) as z:
        if evidence is None:
            evidence=json.loads(z.read('HealthCar_Motor/EVIDENCE_SHA256.json'))
        data=verified_member(z,SOURCE_TABLE,evidence,MAX_ARCHIVED_SOURCE_BYTES)
    table=pd.read_csv(BytesIO(data))
    require(set(COLUMNS).issubset(table.columns) and
            len(table)==952 and table.source_member.is_unique,
            'frozen Paderborn feature table schema/rows/source IDs changed')
    return table,sha(data)


def model_bundle(archive, fold):
    require(type(fold) is int and fold in (1,2,3),
            'Paderborn model fold must be 1, 2 or 3')
    with safe_zip(archive) as z:
        evidence=json.loads(z.read('HealthCar_Motor/EVIDENCE_SHA256.json'))
        model_name=f'{MODEL_PREFIX}A_fold{fold}_fusion.joblib'
        raw=verified_member(z,model_name,evidence,MAX_MODEL_BYTES)
    # Executable pickle is only read after the entire original archive
    # matches the project's frozen SHA and member hashes match evidence.
    try:
        artifact=joblib.load(BytesIO(raw))
    except Exception as exc:
        raise MotorNewInputError('pinned Motor model could not load') from exc
    require(isinstance(artifact,dict), 'invalid Paderborn artifact')
    return artifact,sha(raw)


def fold_of_bearing(bearing):
    require(isinstance(bearing,str), 'bearing must be a source string')
    folds=[n for n,r in enumerate(CARDS[0]['split'],1) if bearing in r['test']]
    require(len(folds)==1,'source bearing not in one unique frozen Motor test fold')
    return folds[0]


def manifest_for(bearing, source_sha, input_sha):
    return {
        'schema_version':SCHEMA,
        'task':'bearing_condition_monitoring',
        'evidence_domain':'Paderborn laboratory drive-bearing condition',
        'bearing_id':bearing,'asset_id':'PADERBORN_'+bearing,
        'source_table_sha256':source_sha,
        'original_motor_zip_sha256':ORIGINAL_ZIP_SHA,
        'fold':fold_of_bearing(bearing),'input_sha256':input_sha,
        'input_kind':'caller_completed_paderborn_features_no_labels',
        'clock':'source_measurement_datetime',
    }


def check_manifest(data, expected_table_sha):
    require(isinstance(data,dict) and set(data)==set(manifest_for('K001','a'*64,'b'*64)),
            'unexpected Motor manifest fields')
    expected=manifest_for(data.get('bearing_id'),expected_table_sha,data.get('input_sha256'))
    require(data==expected and isinstance(data['input_sha256'],str) and
            len(data['input_sha256'])==64 and
            all(ch in '0123456789abcdef' for ch in data['input_sha256']),
            'Motor manifest source/fold/task/clock/hash mismatch')
    return data


def parse_rows(csv_bytes, declaration, table):
    require(0<len(csv_bytes)<=MAX_INPUT_BYTES,'missing/oversized Motor input CSV')
    try:
        reader=csv.DictReader(StringIO(csv_bytes.decode('utf-8-sig'),newline=''),strict=True)
        require(reader.fieldnames==list(COLUMNS),
                'Motor input must have exact label-free completed-feature columns')
        input_records=list(reader)
    except (UnicodeError,csv.Error) as exc:
        raise MotorNewInputError('malformed Motor input CSV') from exc
    require(0<len(input_records)<=1000,'empty/oversized Motor input records')
    source=table[table.bearing_id==declaration['bearing_id']]
    require(len(source)>0,'bearing not present in original Motor feature table')
    by_id={r['source_member']:r for r in source.to_dict('records')}
    seen=set()
    ordered=[]
    prev_clock=None
    for i,item in enumerate(input_records,1):
        require(None not in item and all(x is not None for x in item.values()),
                'bad completed-record CSV shape')
        member=item['source_member']
        require(member not in seen and member in by_id,
                'duplicate/unknown original Motor source member')
        seen.add(member)
        original=by_id[member]
        require(item['bearing_id']==declaration['bearing_id'] and
                item['condition_id']==str(original['condition_id']) and
                item['source_datetime']==str(original['source_datetime']),
                'Motor source member identity, clock or condition mismatch')
        try:
            clock=datetime.strptime(item['source_datetime'],'%d.%m.%Y %H:%M:%S')
        except ValueError as exc:
            raise MotorNewInputError('invalid source measurement datetime') from exc
        require(prev_clock is None or clock>=prev_clock,
                'source records are not in chronological order')
        prev_clock=clock
        row=dict(asset_id=declaration['asset_id'],**{k:item[k] for k in META})
        for field in A_FEATURES:
            try:
                value=float(item[field])
            except (TypeError,ValueError) as exc:
                raise MotorNewInputError('non-numeric completed feature: '+field) from exc
            expected=float(original[field])
            require(math.isfinite(value) and math.isfinite(expected) and
                    math.isclose(value,expected,abs_tol=1e-9,rel_tol=1e-12),
                    'caller completed feature differs from frozen source: '+field)
            row[field]=value
        ordered.append(row)
    return ordered


def read_and_validate(manifest_file,input_csv,archive):
    manifest_file=Path(manifest_file)
    input_csv=Path(input_csv)
    require(manifest_file.is_file() and not manifest_file.is_symlink() and
            0<manifest_file.stat().st_size<=MAX_MANIFEST_BYTES,
            'missing/unsafe Motor manifest')
    require(input_csv.is_file() and not input_csv.is_symlink() and
            0<input_csv.stat().st_size<=MAX_INPUT_BYTES,
            'missing/unsafe Motor completed-feature CSV')
    try:
        declared=json.loads(manifest_file.read_text('utf-8'))
    except (UnicodeError,ValueError) as exc:
        raise MotorNewInputError('invalid Motor manifest JSON') from exc
    table,source_sha=archived_feature_table(archive)
    declaration=check_manifest(declared,source_sha)
    raw=input_csv.read_bytes()
    require(sha(raw)==declaration['input_sha256'],
            'caller Motor input bytes differ from manifest SHA-256')
    rows=parse_rows(raw,declaration,table)
    return declaration,rows


def run(manifest_file,input_csv,original_zip,output_dir,*,load_model=model_bundle):
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'output must be new with an existing parent')
    declaration,rows=read_and_validate(manifest_file,input_csv,original_zip)
    artifact,modelsha=load_model(original_zip,declaration['fold'])
    try:
        model=PaderbornConditionRuntime(bearing_id=declaration['bearing_id'],artifact=artifact)
        results=[model.step(row) for row in rows]
    except Exception as exc:
        raise MotorNewInputError('Motor frozen inference failed without accepting output') from exc
    require(len(results)==len(rows) and
            all(r['task']=='bearing_condition_monitoring' and
                r['identity']['source_id']==row['source_member'] and
                r['identity']['asset_id']==declaration['asset_id'] and
                r['scope']['fully_integrated'] is False and
                r['physical_failure_probability'] is None and
                r['status']=='available'
                for row,r in zip(rows,results)),
            'unexpected unavailable or wrong-source Motor result')
    encoded=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n'
                    for r in results).encode('utf-8')
    report={
        'schema_version':'healthcar.g5_motor_paderborn_new_input_result.v1',
        'status':'passed','task':'bearing_condition_monitoring',
        'source_scope':'historical_Paderborn_laboratory_bearing_only',
        'bearing_id':declaration['bearing_id'],
        'source_table_sha256_verified':declaration['source_table_sha256'],
        'input_sha256_verified':declaration['input_sha256'],
        'original_motor_package_sha256_verified':ORIGINAL_ZIP_SHA,
        'frozen_model_sha256_verified':modelsha,
        'records':len(results),
        'source_feature_rows_verified':len(rows),
        'review_records':sum(int(r['decision']['review']) for r in results),
        'research_notifications':sum(int(r['decision']['notification']) for r in results),
        'runtime_jsonl_sha256':sha(encoded),
        'raw_waveform_provenance_recomputed':False,
        'independent_physical_EV_bearings_validated':False,
        'full_g5_acceptance':False,'g6_independent_ev_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'motor_new_input_results.jsonl').open('xb') as f:f.write(encoded)
        (output/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'summary.json').write_text(json.dumps({'status':'failed','do_not_consume':True})+'\n')
        raise
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--original-motor-zip',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args(argv)
    try:
        answer=run(args.manifest,args.input,args.original_motor_zip,args.output_dir)
    except (MotorNewInputError,OSError,TypeError,ValueError) as exc:
        print('MOTOR G5 NEW INPUT BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(answer,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
