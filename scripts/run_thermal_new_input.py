"""Source-attested Thermal CUPRA ten-second snapshots -> four frozen horizons.

Research use only. The input is an exact chronological prefix of one
immutable published 10s grid segment, NOT arbitrary live OBD or independent EV.
Never trust unpinned joblib or leak the retrospective evaluation target.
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
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'components/thermal/scripts')]
from thermal_runtime import ThermalSessionRuntime, SOURCES, CFG, HORIZONS, SIGNALS
from healthcar.g5_streaming import JsonlStream, StreamIntegrityError

SCHEMA = 'healthcar.g5_thermal_cupra_completed_snapshots.v1'
ARCHIVE_SHA = '6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4'
GRID_MEMBER = 'data/processed/thermal_grid_10s.parquet'
IDENTITY = ('asset_id', 'session_id', 'time')
CHANNELS = tuple(SIGNALS)
COLUMNS = IDENTITY + tuple(k for c in CHANNELS
                           for k in (c, c+'_age_s', c+'_source_time'))
MAX_CSV_BYTES = 5_000_000
MAX_GRID_BYTES = 20_000_000
MAX_MODEL_BYTES = 35_000_000

class ThermalInputError(ValueError):
    """Original Thermal archive/source or model-specific input was rejected."""


def require(ok, message):
    if not ok: raise ThermalInputError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda: f.read(1 << 20), b''):
            digest.update(part)
    return digest.hexdigest()


def trusted_archive(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and
            sha_file(path) == ARCHIVE_SHA and
            ARCHIVE_SHA == SOURCES['package_sha256'],
            'unapproved original Thermal archive SHA-256')
    return ZipFile(path)


def verified_member(z, member, cap):
    name='HealthCar_Thermal/'+member
    require(z.namelist().count(name)==1,
            'missing/ambiguous original Thermal file: '+member)
    info=z.getinfo(name)
    require(0 < info.file_size <= cap, 'unexpected original member size')
    data=z.read(name)
    require(sha(data)==SOURCES['files_sha256'].get(member),
            'original Thermal member hash mismatch: '+member)
    return data


def verified_grid(archive):
    with trusted_archive(archive) as z:
        raw=verified_member(z, GRID_MEMBER, MAX_GRID_BYTES)
    # Prefer the standard Parquet engine. If unavailable, the research-only
    # fallback supports ONLY this exact SHA-pinned 90,579-row original grid.
    # Never use this limited decoder for arbitrary Parquet/vehicle data.
    try:
        grid = pd.read_parquet(BytesIO(raw))
    except ImportError:
        try:
            from read_pinned_thermal_grid import decode_pinned_grid
            grid = decode_pinned_grid(raw)
        except (ImportError, OSError) as exc:
            raise ThermalInputError(
                'No Parquet engine; original-grid fallback requires thrift '
                'and system libsnappy.so.1') from exc
    require(len(grid)==90579 and set(COLUMNS).issubset(grid.columns),
            'original Thermal completed 10s grid row/schema mismatch')
    return grid, sha(raw)


def original_models(archive, asset):
    require(asset in CFG['vehicles'], 'unsupported original CUPRA vehicle')
    bundles, hashes = {}, {}
    with trusted_archive(archive) as z:
        for horizon in HORIZONS:
            member=f'results/models/{asset}_h{horizon}.joblib'
            content=verified_member(z,member,MAX_MODEL_BYTES)
            # Entire source archive and the exact model member bytes have both
            # been authenticated before the unsafe pickle-backed read.
            try: bundles[horizon]=joblib.load(BytesIO(content))
            except Exception as exc:
                raise ThermalInputError('pinned Thermal model could not load: '+member) from exc
            hashes[str(horizon)]=sha(content)
    return bundles,hashes


def ordered_source(grid,asset,session):
    require(asset in CFG['vehicles'] and
            session in SOURCES['sessions'] and
            session.startswith(asset+'_'),
            'unsupported CUPRA vehicle/recording segment')
    source=grid[(grid.asset_id==asset)&(grid.session_id==session)]
    require(not source.empty, 'original CUPRA segment empty')
    require(source.time.is_unique, 'duplicate original grid clocks')
    return source.sort_values('time',kind='stable').to_dict('records')


def manifest_for(asset,session,grid_sha,csv_sha):
    require(asset in CFG['vehicles'] and session in SOURCES['sessions'] and
            session.startswith(asset+'_'),'unsupported CUPRA source identity')
    return {
        'schema_version': SCHEMA,
        'component':'thermal',
        'tasks':['coolant_inlet_temperature_monitoring',
                 'coolant_inlet_temperature_forecast'],
        'asset_id':asset, 'session_id':session,
        'source_id':'TUM_UDS_'+session,
        'source_clock':'original_timezone_unspecified_10s_grid',
        'source_segment_bounds':SOURCES['sessions'][session],
        'forecast_horizons_seconds':[30,60,120],
        'monitoring_delay_seconds':10,
        'source_grid_sha256':grid_sha,
        'original_package_sha256':ARCHIVE_SHA,
        'frozen_horizon_model_sha256':{
            str(h):SOURCES['files_sha256'][f'results/models/{asset}_h{h}.joblib']
            for h in HORIZONS},
        'input_sha256':csv_sha,
        'input_kind':'archived_completed_causal_snapshots_no_future_targets',
    }


def verify_manifest(data, source_hash):
    require(isinstance(data,dict) and 'asset_id' in data
            and 'session_id' in data,'missing Thermal asset/session')
    expected=manifest_for(data['asset_id'],data['session_id'],
                          source_hash,data.get('input_sha256'))
    require(data==expected and isinstance(data['input_sha256'],str) and
            len(data['input_sha256'])==64 and
            all(c in '0123456789abcdef' for c in data['input_sha256']),
            'Thermal source/clock/horizon/model/manifest mismatch')
    return expected


def iso(value):
    if value is None or pd.isna(value): return ''
    return pd.Timestamp(value).isoformat()


def encode_source_field(field,value):
    if field in ('time',) or field.endswith('_source_time'):
        return iso(value)
    if field in ('asset_id','session_id'): return str(value)
    if value is None or pd.isna(value): return ''
    return format(float(value),'.17g')


def decode_input(raw,declaration,grid):
    require(0<len(raw)<=MAX_CSV_BYTES and sha(raw)==declaration['input_sha256'],
            'modified/empty/oversized Thermal input CSV')
    try:
        reader=csv.DictReader(StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        require(reader.fieldnames==list(COLUMNS),
                'Thermal input must have only approved causal snapshot fields')
        rows=list(reader)
    except (UnicodeError,csv.Error) as exc:
        raise ThermalInputError('bad Thermal input CSV') from exc
    source=ordered_source(grid,declaration['asset_id'],declaration['session_id'])
    require(0<len(rows)<=len(source),
            'Thermal input must be a nonempty original chronological prefix')
    accepted=[]
    for index,(given,original) in enumerate(zip(rows,source),1):
        require(None not in given and all(v is not None for v in given.values()),
                'malformed Thermal input row')
        clean={'asset_id':declaration['asset_id'],
               'session_id':declaration['session_id']}
        require(given['asset_id']==clean['asset_id'] and
                given['session_id']==clean['session_id'],
                'Thermal input source identity changed')
        for field in COLUMNS[2:]:
            raw_value=given[field]
            original_value=original[field]
            if field=='time' or field.endswith('_source_time'):
                reference=iso(original_value)
                require(raw_value==reference,
                        'modified original Thermal source clock: '+field)
                clean[field]=None if not reference else pd.Timestamp(reference)
            else:
                if raw_value=='':
                    require(pd.isna(original_value),
                            'source has a value but caller marked it missing: '+field)
                    clean[field]=np.nan
                else:
                    try: value=float(raw_value)
                    except (TypeError,ValueError) as exc:
                        raise ThermalInputError('invalid Thermal sensor value: '+field) from exc
                    require(math.isfinite(value) and pd.notna(original_value) and
                            math.isfinite(float(original_value)) and
                            math.isclose(value,float(original_value),
                                         rel_tol=1e-12,abs_tol=1e-8),
                            'modified original Thermal completed sensor: '+field)
                    clean[field]=value
        accepted.append(clean)
    return accepted


def run(manifest_path,input_path,original_zip,output_dir,*,model_loader=original_models):
    manifest_path,input_path=Path(manifest_path),Path(input_path)
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'choose a fresh Thermal results directory')
    require(manifest_path.is_file() and not manifest_path.is_symlink() and
            0<manifest_path.stat().st_size<32768,'invalid Thermal source manifest')
    require(input_path.is_file() and not input_path.is_symlink() and
            0<input_path.stat().st_size<=MAX_CSV_BYTES,'invalid Thermal input CSV')
    grid,grid_sha=verified_grid(original_zip)
    try: declared=json.loads(manifest_path.read_text('utf-8'))
    except (ValueError,UnicodeError) as exc:
        raise ThermalInputError('invalid Thermal JSON manifest') from exc
    declaration=verify_manifest(declared,grid_sha)
    inputs=decode_input(input_path.read_bytes(),declaration,grid)
    bundles,hashes=model_loader(original_zip,declaration['asset_id'])
    require(hashes==declaration['frozen_horizon_model_sha256'],
            'frozen horizon model evidence mismatch')
    # Stream one record at a time instead of holding four results per
    # original completed snapshot in memory. Partial output is never final.
    output.mkdir(parents=False, exist_ok=False)
    quality = {}
    counts = {'available': 0, 'unavailable': 0, 'notifications': 0}
    try:
        runtime = ThermalSessionRuntime(
            asset_id=declaration['asset_id'],
            session_id=declaration['session_id'],
            bundles=bundles)
        with JsonlStream(output/'thermal_new_input_results.jsonl') as stream:
            for row in inputs:
                result = runtime.step(row)
                quality[result['input_quality']] = quality.get(result['input_quality'],0)+1
                snapshots = [
                    result['monitoring'],
                    result['forecasts'][30],
                    result['forecasts'][60],
                    result['forecasts'][120],
                ]
                for event in snapshots:
                    require(
                        event['identity']['asset_id']==declaration['asset_id']
                        and event['identity']['source_id']==declaration['source_id']
                        and event['scope']['fully_integrated'] is False
                        and event['physical_failure_probability'] is None,
                        'Thermal output source separation/physical scope invalid')
                    require(event['status'] in ('available','unavailable'),
                            'Thermal model result missing availability state')
                    counts[event['status']] += 1
                    counts['notifications'] += int(event['decision']['notification'])
                    stream.write(event)
            output_attestation = stream.finish(4*len(inputs))
    except Exception as exc:
        (output/'failure.json').write_text(
            json.dumps({
                'status':'failed',
                'do_not_consume':True,
                'reason':'Thermal output not accepted: '+str(exc),
                'g5_full_acceptance':False,
            })+'\n', encoding='utf-8')
        raise ThermalInputError('Thermal input/model/output failed; no accepted summary') from exc
    summary = {
        'schema_version':'healthcar.g5_thermal_new_input_result.v1',
        'status':'passed',
        'asset_id':declaration['asset_id'],
        'session_id':declaration['session_id'],
        'completed_snapshots':len(inputs),
        'normalized_results':output_attestation['count'],
        'available':counts['available'],
        'unavailable':counts['unavailable'],
        'research_notifications':counts['notifications'],
        'input_quality_states':quality,
        'source_grid_sha256_verified':grid_sha,
        'input_csv_sha256_verified':declaration['input_sha256'],
        'original_package_sha256_verified':ARCHIVE_SHA,
        'frozen_horizon_model_sha256_verified':hashes,
        'result_jsonl_sha256':output_attestation['sha256'],
        'result_jsonl_bytes':output_attestation['bytes'],
        'output_streamed_atomically_after_full_count_verified':True,
        'raw_source_waveforms_or_original_parquet_rebuilt':False,
        'physical_EV_cooling_faults_validated':False,
        'g5_full_acceptance':False,
        'g6_independent_ev_acceptance':False,
    }
    try:
        with (output/'summary.json').open('x',encoding='utf-8') as handle:
            json.dump(summary,handle,indent=2,allow_nan=False)
            handle.write('\n')
    except OSError:
        (output/'failure.json').write_text(
            json.dumps({'status':'failed','do_not_consume':True})+'\n',
            encoding='utf-8')
        raise
    return summary

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--original-thermal-zip',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args(argv)
    try: result=run(args.manifest,args.input,args.original_thermal_zip,args.output_dir)
    except (ThermalInputError,OSError,ValueError,TypeError) as exc:
        print('THERMAL G5 INPUT BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
