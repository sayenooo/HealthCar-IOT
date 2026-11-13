"""Trusted historical Charging 100ms trial source and label-free input contract.

Only a *chronological prefix* from a pinned original OSF research recording.
No extrapolated time grid, synthetic labels, fault prediction or EV identity.
"""
import csv
import hashlib
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from read_pinned_charging_grid import decode_pinned_grid, GRID_SHA

ARCHIVE_SHA='9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160'
ARCHIVE_ROOT='HealthCar_Charging/'
GRID_MEMBER='data/processed/charging_grid_100ms.parquet'
SCHEMA='healthcar.g5_charging_current_completed_100ms.v1'
COLUMNS=('trial_id','time_s','current','current_age_s','current_source_s',
         'voltage','voltage_age_s','voltage_source_s')
MAX_CSV=2_000_000
SOURCES=json.loads((ROOT/'components/charging/reference/runtime_sources.json').read_text('utf-8'))

class ChargingSourceError(ValueError):
    """Unsupported Charging input or inconsistent original-source identity."""


def require(ok,reason):
    if not ok:
        raise ChargingSourceError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):
            digest.update(chunk)
    return digest.hexdigest()


def original_member(archive,relative,maximum):
    archive=Path(archive)
    require(archive.is_file() and not archive.is_symlink()
            and file_sha(archive)==ARCHIVE_SHA
            and SOURCES['package_sha256']==ARCHIVE_SHA,
            'unapproved complete original Charging research ZIP')
    with ZipFile(archive) as z:
        name=ARCHIVE_ROOT+relative
        require(z.namelist().count(name)==1,'ambiguous original Charging source member')
        info=z.getinfo(name)
        require(0<info.file_size<=maximum,'oversized/empty original Charging member')
        raw=z.read(name)
    require(sha(raw)==SOURCES['files_sha256'].get(relative),
            'original source member evidence SHA-256 mismatch: '+relative)
    return raw


def approved_grid(archive):
    raw=original_member(archive,GRID_MEMBER,20_000_000)
    try:
        frame=pd.read_parquet(BytesIO(raw))
    except ImportError:
        try:frame=decode_pinned_grid(raw)
        except (ImportError,OSError,ValueError,KeyError,TypeError) as exc:
            raise ChargingSourceError('original Charging 100ms Parquet decoder unavailable') from exc
    require(len(frame)==237582 and len(frame.columns)==17
            and frame.trial_id.nunique()==313
            and set(COLUMNS).issubset(frame.columns)
            and len(SOURCES['trials'])==238,
            'original Charging source grid shape or trial inventory differs')
    selection=frame[frame.trial_id.isin(SOURCES['trials'])]
    require(len(selection)==202244 and selection.trial_id.nunique()==238,
            'frozen Charging monitoring research trial count/rows mismatch')
    return frame,GRID_SHA


def original_trial_rows(frame,trial):
    require(isinstance(trial,str) and trial in SOURCES['trials'],
            'unknown or out-of-study Charging trial')
    selected=frame[frame.trial_id==trial].sort_values('time_s',kind='stable')
    require(not selected.empty and selected.time_s.is_unique,
            'original Charging trial missing/duplicate 100ms source clocks')
    return selected.to_dict('records')


def manifest_for(trial,input_hash):
    require(isinstance(trial,str) and trial in SOURCES['trials'],
            'unapproved frozen research trial')
    record=SOURCES['trials'][trial]
    fold=record['fold']
    require(type(fold) is int and fold in (0,1,2,3),'invalid original current model fold')
    model_path=f'results/monitoring/models/fold{fold}.joblib'
    return dict(
        schema_version=SCHEMA,
        component='charging',
        tasks=['charging_current_response_monitoring',
               'charging_current_response_expectation'],
        evidence_domain='controlled_PQ_charging_response_main_subset_no_physical_EV_holdout',
        trial_id=trial,asset_id='OSF94gkc_trial_'+trial,
        source_id='OSF94gkc:'+record['sha256'],
        source_clock='seconds_since_individual_recording_start_100ms',
        original_grid_sha256=GRID_SHA,
        original_charging_zip_sha256=ARCHIVE_SHA,
        heldout_fold=fold,model_member=model_path,
        frozen_model_member_sha256=SOURCES['files_sha256'][model_path],
        input_sha256=input_hash,
        input_kind='original_chronological_100ms_prefix_current_voltage_only_no_targets')


def validate_manifest(value):
    require(isinstance(value,dict) and 'trial_id' in value,
            'missing Charging trial manifest')
    expected=manifest_for(value['trial_id'],value.get('input_sha256'))
    require(value==expected and
            isinstance(value['input_sha256'],str) and
            len(value['input_sha256'])==64 and
            all(c in '0123456789abcdef' for c in value['input_sha256']),
            'Charging source/model/clock/horizon/bytes declaration mismatch')
    return expected


def cell(value):
    if value is None or pd.isna(value):return ''
    return format(float(value),'.17g')


def make_csv(rows):
    buffer=StringIO(newline='')
    writer=csv.DictWriter(buffer,fieldnames=list(COLUMNS),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({key:str(row[key]) if key=='trial_id' else cell(row[key])
                         for key in COLUMNS})
    raw=buffer.getvalue().encode('utf-8')
    require(0<len(raw)<=MAX_CSV,'Charging source export oversized')
    return raw


def validate_rows(raw,manifest,frame):
    require(0<len(raw)<=MAX_CSV and sha(raw)==manifest['input_sha256'],
            'original Charging CSV bytes differ from declared SHA')
    try:
        reader=csv.DictReader(StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        require(reader.fieldnames==list(COLUMNS),
                'Charging input must be exact target-free completed features')
        submitted=list(reader)
    except (csv.Error,UnicodeError) as exc:
        raise ChargingSourceError('invalid Charging completed feature CSV') from exc
    originals=original_trial_rows(frame,manifest['trial_id'])
    require(0<len(submitted)<=len(originals),
            'Charging records must be an original chronological prefix')
    accepted=[]
    for idx,(row,reference) in enumerate(zip(submitted,originals),1):
        require(None not in row and all(v is not None for v in row.values())
                and row['trial_id']==manifest['trial_id'],
                'unsupported Charging row shape/source identity')
        item={'trial_id':manifest['trial_id'],
              'source_id':manifest['source_id']}
        for field in COLUMNS[1:]:
            expected=reference[field]
            rawvalue=row[field]
            if rawvalue=='':
                require(pd.isna(expected),
                        'original Charging sensor cannot become missing: '+field)
                item[field]=np.nan
                continue
            try:value=float(rawvalue)
            except (TypeError,ValueError) as exc:
                raise ChargingSourceError('non-numeric original Charging sensor field: '+field) from exc
            tol=1e-9 if field=='time_s' else 1e-9
            require(math.isfinite(value) and pd.notna(expected)
                    and math.isfinite(float(expected)) and
                    math.isclose(value,float(expected),
                                 rel_tol=0 if field=='time_s' else 1e-12,
                                 abs_tol=tol),
                    'changed original Charging 100ms source value/clock: '+field)
            item[field]=value
        accepted.append(item)
    return accepted
