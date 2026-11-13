"""Fail-closed comparison of TWO completed original-source Charging B audits.

No predictions, no raw source loading, no EV fault acceptance. Only hashes,
counts, source/model identity and separately persisted run attestations.
"""
import argparse
import hashlib
import json
from pathlib import Path

SOURCE_SHA='9907a93b1be4d515933a3dfa29d66b723b0e67f87a8913b1bd91d998f7ab4160'
RAW_SHA='a97a1e13c0ab0b1dc5533266290b7fe557a563c28db3b53afc9f240f4d369181'
MODEL_SHA='e059fa5cfb79db8d3535e37a2e5dab5cf8d0cced32bf88ec901b5ec5b79504a5'
EXPECTED_STREAM_SHA='610177f7efbcfb34a0dc62ac3edd98b5d27fd045c4b44e218845b01e0fd25b8c'
REQUIRED_COUNTS={'original_session_rows':441077,'post_groups':92,
                 'matched_frozen_events':155841,'reference_events_matched':155841,
                 'notified_events':14785}


def sha(x):
    return hashlib.sha256(x).hexdigest()


def read_attested(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=65536:
        raise ValueError('Unsafe, missing or oversized Charging B report')
    raw=p.read_bytes()
    data=json.loads(raw)
    if not isinstance(data,dict):
        raise ValueError('Charging B report is not an object')
    if (data.get('status')!='passed'
        or data.get('schema_version')!='healthcar.g5.charging_risk_original_frozen.v1'
        or data.get('original_zip_sha256')!=SOURCE_SHA
        or data.get('original_source_dataset_zip_sha256')!=RAW_SHA
        or data.get('frozen_model_sha256')!=MODEL_SHA
        or any(data.get(k)!=v or type(data.get(k)) is not int for k,v in REQUIRED_COUNTS.items())
        or data.get('source_separated') is not True
        or data.get('fully_integrated') is not False
        or data.get('g5_full_acceptance') is not False
        or data.get('g6_independent_ev_acceptance') is not False
        or data.get('physical_ev_faults_validated') is not False):
        raise ValueError('Charging B report is not the complete original-source scoped replay')
    stream=data.get('normalized_event_stream_sha256')
    if stream!=EXPECTED_STREAM_SHA:
        raise ValueError('Ordered normalized event stream differs from pinned original full-source replay')
    if not isinstance(stream,str) or len(stream)!=64 or any(c not in '0123456789abcdef' for c in stream):
        raise ValueError('Missing or invalid complete ordered-event-stream digest')
    if (data.get('canonical_normalized_event_bytes_identical') is not True
        and data.get('bytes_identical_normalized_events') is not True):
        raise ValueError('Missing exact archived normalized-event evidence')
    return data,sha(raw)


def compare(first,second):
    left_path,right_path=Path(first),Path(second)
    if left_path.resolve()==right_path.resolve():
        raise ValueError('Two distinct real saved report files required')
    left,left_sha=read_attested(left_path)
    right,right_sha=read_attested(right_path)
    fields=set(REQUIRED_COUNTS)|{
        'normalized_event_stream_sha256','original_zip_sha256',
        'frozen_model_sha256','original_source_dataset_zip_sha256',
        'model_family','scope','source_separated'}
    mismatches=sorted(k for k in fields if left.get(k)!=right.get(k))
    if mismatches:
        raise ValueError('Complete Charging B run mismatch: '+','.join(mismatches))
    return {'schema_version':'healthcar.g6.charging_b_two_replay_comparison.v1',
            'status':'matched','compared_reports':2,
            'original_archive_rows':left['original_session_rows'],
            'charging_posts':left['post_groups'],
            'events_compared_per_run':left['matched_frozen_events'],
            'ordered_normalized_stream_sha256':left['normalized_event_stream_sha256'],
            'report_sha256_identical':left_sha==right_sha,
            'scoped_charging_b_reproducibility':True,
            'g5_full_acceptance':False,'g6_complete_acceptance':False,
            'independent_physical_ev_fault_validation':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first',type=Path,required=True)
    parser.add_argument('--second',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        report=compare(args.first,args.second)
    except (ValueError,OSError,TypeError) as exc:
        print('CHARGING B REPLAY COMPARISON FAILED: '+str(exc))
        return 1
    print(json.dumps(report,indent=2,sort_keys=True))
    return 0

if __name__=='__main__':
    raise SystemExit(main())
