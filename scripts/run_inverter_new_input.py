"""Original-source-bound Inverter IGBT completed-capture new-input adapter.

This accepts an exact chronological PREFIX of one original research session,
never target/label/future values. Published feature-level lineage only: the
raw high-frequency waveform is NOT independently extracted or validated.
"""
import argparse
import csv
from io import BytesIO, StringIO
import hashlib
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/inverter/scripts')]
from inverter_runtime import IGBTSessionRuntime, SOURCES, FEATURES_A

SCHEMA = 'healthcar.g5_inverter_igbt_completed_captures.v1'
ARCHIVE_SHA = '5ce8d955989ac46a08ed3b327e4fbb63740da5de5a9176647bb3b35293787343'
SOURCE_MEMBER = 'results/modeling_cohort.csv'
METADATA = ('device_id','session_id','source_member','capture_index','epoch','setting_epoch','switching_capture')
NUMERICAL = (*FEATURES_A, 'vce_on_median')
COLUMNS = (*METADATA, *NUMERICAL)
MAX_INPUT_BYTES = 1_000_000
MAX_MODEL_BYTES = 10_000_000


class InverterNewInputError(ValueError):
    """Pinned original IGBT device/session/input/model source requirement failed."""


def require(ok, message):
    if not ok: raise InverterNewInputError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for data in iter(lambda: source.read(1 << 20), b''):
            digest.update(data)
    return digest.hexdigest()


def trusted_zip(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink()
            and file_sha(path) == ARCHIVE_SHA
            and ARCHIVE_SHA == SOURCES['package_sha256'],
            'unsafe/incorrect original Inverter ZIP SHA-256')
    return ZipFile(path)


def member(z, rel, cap):
    name = 'HealthCar_Inverter/' + rel
    require(z.namelist().count(name) == 1,
            'ambiguous/missing original Inverter member: ' + rel)
    info = z.getinfo(name)
    require(0 < info.file_size <= cap,
            'oversized/empty frozen Inverter member: ' + rel)
    value = z.read(name)
    require(sha(value) == SOURCES['files_sha256'].get(rel),
            'pinned Inverter member evidence mismatch: ' + rel)
    return value


def original_cohort(archive):
    with trusted_zip(archive) as z:
        raw = member(z, SOURCE_MEMBER, 1_000_000)
    table = pd.read_csv(BytesIO(raw))
    require(len(table) == 622 and set(COLUMNS).issubset(table.columns)
            and len(table.drop_duplicates(['device_id','session_id','capture_index'])) == len(table),
            'original IGBT cohort count/schema/identity changed')
    return table, sha(raw)


def original_model(archive, fold):
    require(type(fold) is int and fold in (1,2,3,4),
            'unknown original IGBT held-out fold')
    with trusted_zip(archive) as z:
        rel = f'results/models/inverter_fold{fold}.joblib'
        raw = member(z, rel, MAX_MODEL_BYTES)
    # The original ZIP SHA and model member hash MUST be checked first:
    # joblib is pickle-based and must never load untrusted uploaded models.
    try: artifact = joblib.load(BytesIO(raw))
    except Exception as exc:
        raise InverterNewInputError('pinned IGBT model deserialization failed') from exc
    require(isinstance(artifact, dict), 'frozen IGBT model is not a dict')
    return artifact, sha(raw)


def pinned_session(device, session):
    matches = [s for s in SOURCES['sessions']
               if s['device_id'] == device and s['session_id'] == session]
    require(len(matches) == 1, 'unsupported original IGBT source session')
    roles = [r for r in SOURCES['roles'] if r['test'] == device]
    require(len(roles) == 1, 'IGBT source device missing its unique held-out fold')
    return matches[0], roles[0]['fold']


def manifest_for(device, session, source_hash, csv_hash):
    record,fold = pinned_session(device,session)
    return {
        'schema_version': SCHEMA, 'component': 'inverter',
        'tasks': ['conditional_vce_monitoring','future_vce_indicator'],
        'device_id': device, 'session_id': session,
        'asset_id': 'NASA_IGBT_' + device,
        'source_member': record['source_member'],
        'source_start_epoch': record['start_epoch'],
        'clock': 'original_source_epoch_not_unix',
        'fold': fold,
        'frozen_model_member_sha256':
            SOURCES['files_sha256'][f'results/models/inverter_fold{fold}.joblib'],
        'source_cohort_sha256': source_hash,
        'original_package_sha256': ARCHIVE_SHA,
        'input_csv_sha256': csv_hash,
        'input_kind': 'original_completed_capture_features_without_targets',
    }


def check_manifest(manifest, source_hash):
    require(isinstance(manifest,dict) and
            'device_id' in manifest and 'session_id' in manifest,
            'missing source device/session')
    expected = manifest_for(
        manifest['device_id'], manifest['session_id'],
        source_hash, manifest.get('input_csv_sha256'))
    require(manifest == expected and isinstance(manifest['input_csv_sha256'],str)
            and len(manifest['input_csv_sha256']) == 64
            and all(c in '0123456789abcdef' for c in manifest['input_csv_sha256']),
            'incompatible Inverter task/source/time/fold/model/sha manifest')
    return expected


def session_records(cohort, device, session):
    original = cohort[(cohort.device_id == device) & (cohort.session_id == session)].copy()
    require(len(original) > 0, 'source session absent from original IGBT cohort')
    original = original.sort_values(['epoch','capture_index'],kind='stable')
    return original.to_dict('records')


def decode_and_verify(raw, manifest, cohort):
    require(0 < len(raw) <= MAX_INPUT_BYTES and sha(raw) == manifest['input_csv_sha256'],
            'modified/oversized/empty Inverter CSV input')
    try:
        reader = csv.DictReader(StringIO(raw.decode('utf-8-sig'),newline=''), strict=True)
        require(reader.fieldnames == list(COLUMNS), 'Inverter input must have exactly approved target-free columns')
        submitted = list(reader)
    except (UnicodeError, csv.Error) as exc:
        raise InverterNewInputError('invalid completed-capture CSV encoding/shape') from exc
    originals = session_records(cohort,manifest['device_id'],manifest['session_id'])
    require(0 < len(submitted) <= len(originals),
            'input must be a nonempty original chronological session prefix')
    result = []
    for pos,(item,reference) in enumerate(zip(submitted,originals),1):
        require(None not in item and all(v is not None for v in item.values()),
                'malformed input completed-capture fields')
        for field in ('device_id','session_id','source_member'):
            require(item[field] == str(reference[field]),
                    'wrong original IGBT source session/member at record ' + str(pos))
        clean = {k:item[k] for k in ('device_id','session_id','source_member')}
        clean['asset_id'] = manifest['asset_id']
        for field in ('capture_index','epoch','setting_epoch',*NUMERICAL):
            try:
                value=float(item[field]); target=float(reference[field])
            except (TypeError,ValueError) as exc:
                raise InverterNewInputError('non-numeric IGBT feature: '+field) from exc
            # Epoch values are ~3.3e9 in source scale. A relative tolerance
            # here would admit millisecond-scale forged source clocks.
            clock_field = field in ('epoch', 'setting_epoch', 'capture_index')
            abs_tolerance = 0 if field == 'capture_index' else (1e-6 if clock_field else 1e-9)
            require(math.isfinite(value) and math.isfinite(target) and
                    math.isclose(value,target,
                                 rel_tol=0 if clock_field else 1e-12,
                                 abs_tol=abs_tolerance),
                    'modified historical IGBT feature/clock: '+field)
            if field == 'capture_index':
                require(value.is_integer() and value >= 0,
                        'invalid original capture index')
                clean[field] = int(value)
            else:
                clean[field] = value
        require(item['switching_capture'] in ('True','False'),
                'unsupported IGBT switching boolean encoding')
        require((item['switching_capture'] == 'True') == bool(reference['switching_capture']),
                'modified original switching-capture status')
        clean['switching_capture'] = item['switching_capture'] == 'True'
        result.append(clean)
    return result


def run(manifest_path,input_path,original_zip,output_dir,*,model_loader=original_model):
    manifest_path,input_path = Path(manifest_path),Path(input_path)
    output = Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(), 'choose a fresh Inverter output directory')
    require(manifest_path.is_file() and not manifest_path.is_symlink()
            and 0 < manifest_path.stat().st_size < 32768, 'missing/unsafe Inverter input manifest')
    require(input_path.is_file() and not input_path.is_symlink()
            and 0 < input_path.stat().st_size <= MAX_INPUT_BYTES, 'missing/unsafe Inverter input CSV')
    cohort,source_hash = original_cohort(original_zip)
    try: provided=json.loads(manifest_path.read_text(encoding='utf-8'))
    except (ValueError,UnicodeError) as exc:
        raise InverterNewInputError('invalid Inverter input manifest') from exc
    declaration = check_manifest(provided,source_hash)
    rows = decode_and_verify(input_path.read_bytes(),declaration,cohort)
    artifact,model_hash = model_loader(original_zip,declaration['fold'])
    require(model_hash == declaration['frozen_model_member_sha256'],
            'loaded IGBT frozen model differs from manifest SHA-256')
    try:
        runtime=IGBTSessionRuntime(
            device_id=declaration['device_id'],session_id=declaration['session_id'],artifact=artifact)
        events=[]
        for row in rows:
            answers=runtime.step(row)
            events.extend([answers['A'], answers['B']])
    except Exception as exc:
        raise InverterNewInputError('frozen Inverter runtime failed before result acceptance') from exc
    require(len(events) == 2 * len(rows) and
            all(event['identity']['asset_id'] == declaration['asset_id']
                and event['identity']['source_id'] == declaration['source_member']
                and event['scope']['fully_integrated'] is False
                and event['physical_failure_probability'] is None
                for event in events),
            'invalid original Inverter source separation/physical fault semantics')
    encoded=''.join(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n'
                    for x in events).encode('utf-8')
    summary={
        'schema_version':'healthcar.g5_inverter_new_input_result.v1',
        'status':'passed',
        'device_id':declaration['device_id'],
        'session_id':declaration['session_id'],
        'source_cohort_sha256_verified':source_hash,
        'input_csv_sha256_verified':declaration['input_csv_sha256'],
        'original_archive_sha256_verified':ARCHIVE_SHA,
        'frozen_model_member_sha256_verified':model_hash,
        'records':len(rows),'results':len(events),
        'available':sum(x['status']=='available' for x in events),
        'unavailable':sum(x['status']=='unavailable' for x in events),
        'research_notifications':sum(int(x['decision']['notification']) for x in events),
        'result_jsonl_sha256':sha(encoded),
        'both_tasks_source_session_atomic':True,
        'raw_waveform_features_recomputed':False,
        'independent_EV_inverter_validated':False,
        'g5_full_acceptance':False,
        'g6_independent_ev_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'inverter_new_input_results.jsonl').open('xb') as dest:
            dest.write(encoded)
        (output/'summary.json').write_text(
            json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'summary.json').write_text(
            json.dumps({'status':'failed','do_not_consume':True})+'\n',encoding='utf-8')
        raise
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--original-inverter-zip',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args(argv)
    try: result=run(a.manifest,a.input,a.original_inverter_zip,a.output_dir)
    except (InverterNewInputError,OSError,ValueError,TypeError) as exc:
        print('G5 INVERTER INPUT BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
