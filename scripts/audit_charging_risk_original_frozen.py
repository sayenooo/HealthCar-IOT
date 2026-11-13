"""Reproduce all archived charging-station technical-termination scores, no PyArrow.

Source is an immutable SHA-256-pinned Charging research ZIP and raw nested CSV.
No file or model uploads, no refitting, no EV physical-failure acceptance.
Historical session reports are assumed available at their recorded end, as in
the original research protocol; these are NOT live latency measurements.
"""
import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import joblib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'components/charging/scripts')]
from charging_runtime import ChargingSessionRiskRuntime, SOURCES, CAT, FLAGS
from healthcar.component_results import adapt_result

PACKAGE_ROOT='HealthCar_Charging/'
RAW='data/transactions_source/Dataset.zip'
MODEL='results/session_risk/session_risk_model.joblib'
REFERENCE='results/session_risk/healthcar_session_risk_results.jsonl'


def sha256_file(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_event_bytes(x):
    """Unambiguous normalized event encoding for both per-row and stream SHA."""
    return json.dumps(x, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',',':')).encode('utf-8')


def digest_record(x):
    return hashlib.sha256(canonical_event_bytes(x)).hexdigest()


def checked_member(zipfile, name, hashes):
    member=PACKAGE_ROOT+name
    if zipfile.namelist().count(member)!=1:
        raise ValueError('Original member missing/duplicated: '+name)
    data=zipfile.read(member)
    if hashlib.sha256(data).hexdigest()!=hashes[name]:
        raise ValueError('Original source/model SHA-256 mismatch: '+name)
    return data


def audit(archive, report):
    archive_input = Path(archive)
    report_input = Path(report)
    # IMPORTANT: verify link status BEFORE resolve(); resolve() erases it.
    # Neither original archives nor diagnostic output may be symlinks.
    if archive_input.is_symlink() or report_input.is_symlink():
        raise ValueError('Original ZIP/output symlinks are forbidden')
    archive,report=archive_input.resolve(),report_input.resolve()
    if (not archive.is_file() or archive.is_symlink() or report.exists()
            or report.is_relative_to(archive.parent) or not report.parent.is_dir()):
        raise ValueError('Supply original regular source ZIP and new report outside source directory')
    registry=json.loads((ROOT/'components/research_packages.json').read_text())['packages']['charging']
    if sha256_file(archive)!=registry['sha256']:
        raise ValueError('Five-component registry does not approve this original Charging ZIP')
    with ZipFile(archive) as source:
        hashes=json.loads(source.read(PACKAGE_ROOT+'EVIDENCE_SHA256.json'))
        original_nested=checked_member(source,RAW,hashes)
        # Unpickling must happen only after verification of the original archive
        # and the exact original model member.
        frozen=joblib.load(BytesIO(checked_member(source,MODEL,hashes)))
        with ZipFile(BytesIO(original_nested)) as nested:
            with nested.open('Dataset/Charging_Data.csv') as csv:
                raw=pd.read_csv(csv,encoding='gb18030',
                    usecols=['Start Time','End Time',*CAT,*FLAGS],
                    dtype={name:'string' for name in CAT},low_memory=False)
        if len(raw)!=SOURCES['session_source']['row_count']:
            raise ValueError('Original raw session count differs from source contract')
        original_count=len(raw)
        raw['row_id']=np.arange(len(raw),dtype=np.int64)
        for old,new in (('Start Time','start'),('End Time','end')):
            raw[new]=pd.to_datetime(
                raw[old].str.replace('\t','',regex=False).str.strip(),
                errors='coerce')
        for c in CAT:
            raw[c]=raw[c].str.replace('\t','',regex=False).str.strip()
        raw=raw[raw.start.notna()&raw.end.notna()&raw.end.gt(raw.start)]

        # Keep ONLY digests, not individual source sessions or predictions.
        references={}
        reference_post_counts=Counter()
        with source.open(PACKAGE_ROOT+REFERENCE) as stream:
            for line in stream:
                e=json.loads(line)
                row_id=int(e['source_id'].split('row_')[1])
                post=e['asset_id'].removeprefix('CN_figshare28182251_post_')
                if row_id in references or post not in SOURCES['session_source']['posts']:
                    raise ValueError('Duplicate/unapproved source identity in frozen reference')
                references[row_id]=(post,digest_record(adapt_result(e)))
                reference_post_counts[post]+=1
    matched,notified,per_post=0,0,{}
    canonical_stream = hashlib.sha256()
    # A post's history must NEVER be pooled with another charging post or EV.
    for post,group in raw.groupby(CAT[0],sort=True):
        if post not in SOURCES['session_source']['posts']:
            raise ValueError('Unapproved original charging post identity')
        engine=ChargingSessionRiskRuntime(post,frozen)
        for row in group.to_dict('records'):
            row.update(source_id='Figshare28182251v3:row_'+str(row['row_id']),
                       reported_at=row['end'])
            engine.record_completion(row)
        engine.confirm_history_through(SOURCES['session_source']['end'])
        ref_ids={i for i,(p,_) in references.items() if p==post}
        starts=[{**{k:r[k] for k in CAT},'start':r['start'],
                 'row_id':r['row_id'],
                 'source_id':'Figshare28182251v3:row_'+str(r['row_id'])}
                for r in group[group.row_id.isin(ref_ids)]
                    .sort_values(['start','row_id']).to_dict('records')]
        predicted=engine.step_many(starts)
        if len(predicted)!=len(starts) or len(starts)!=reference_post_counts[post]:
            raise ValueError('Missing/extra original source test events for post')
        for row,event in zip(starts,predicted):
            expected=references.pop(row['row_id'],None)
            if expected is None or expected!=(post,digest_record(event)):
                raise ValueError('Mismatch with original frozen charging B event')
            # Include post-group ordering, canonical event contents and exact
            # per-source boundary in a stable byte-stream fingerprint.
            canonical_stream.update(canonical_event_bytes(event) + b'\n')
            matched+=1
            notified+=int(event['decision']['notification'])
        per_post[post]=len(predicted)
        if len(per_post)%20==0:
            print('Verified original charging-post groups:',len(per_post),flush=True)
    if references or set(per_post)!=set(SOURCES['session_source']['posts']):
        raise ValueError('Unconsumed original reference or missing post')
    return dict(schema_version='healthcar.g5.charging_risk_original_frozen.v1',
        status='passed',original_zip_sha256=registry['sha256'],
        frozen_model_sha256=hashes[MODEL],
        original_source_dataset_zip_sha256=hashes[RAW],
        original_session_rows=original_count,
        post_groups=len(per_post),matched_frozen_events=matched,
        reference_events_matched=matched,notified_events=notified,
        model_family=frozen['selected'],
        normalized_event_stream_sha256=canonical_stream.hexdigest(),
        canonical_normalized_event_bytes_identical=True,
        source_separated=True,fully_integrated=False,
        g5_full_acceptance=False,g6_independent_ev_acceptance=False,
        physical_ev_faults_validated=False,
        scope='Historical reported charging-post technical termination, not physical EV failure')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=audit(args.archive,args.output)
    with args.output.open('x',encoding='utf-8') as stream:
        stream.write(json.dumps(result,ensure_ascii=False,allow_nan=False,
                                sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
