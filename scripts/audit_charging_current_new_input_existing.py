"""Audit one exact original Charging-current new-input stream against frozen events.

Checks original whole-ZIP/grid/input/model/result hashes and archived available
events; original unavailable/quality states remain distinct from fault labels.
Read-only. No fitting or frozen model re-execution in this audit.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
from charging_current_source import (
    approved_grid,validate_rows,validate_manifest,sha,file_sha,
    ARCHIVE_ROOT,ChargingSourceError,require,SOURCES,
)
from healthcar.component_results import adapt_result
from verify_battery_saved_replay import assert_result_matches

REFERENCE='results/monitoring/healthcar_charging_results.jsonl'


def read_reference(archive,trial):
    fullname=ARCHIVE_ROOT+REFERENCE
    expected={}
    evidence=hashlib.sha256()
    total=0
    with ZipFile(archive) as z:
        require(z.namelist().count(fullname)==1,
                'duplicate/missing Charging original reference')
        require(z.getinfo(fullname).file_size<500_000_000,
                'original Charging reference unexpectedly large')
        with z.open(fullname) as handle:
            for raw in handle:
                evidence.update(raw)
                event=json.loads(raw)
                total+=1
                if event['asset_id']!='OSF94gkc_trial_'+trial or event['estimate'] is None:
                    continue
                key=(event['task'],round(float(event['as_of']),9))
                require(key not in expected,'duplicate original Charging result event')
                expected[key]=adapt_result(event)
    require(evidence.hexdigest()==SOURCES['files_sha256'][REFERENCE],
            'original Charging archived model event SHA mismatch')
    return expected,total


def audit(archive,prepared,scored):
    archive=Path(archive).resolve()
    prepared,scored=Path(prepared).resolve(),Path(scored).resolve()
    require(prepared.is_dir() and scored.is_dir() and
            not prepared.is_symlink() and not scored.is_symlink(),
            'existing Charging source/score directories unavailable')
    manifest_path=prepared/'manifest.json'
    input_path=prepared/'completed_current_voltage.csv'
    result_path=scored/'charging_current_results.jsonl'
    summary_path=scored/'summary.json'
    for f,maxbytes in ((manifest_path,32768),(input_path,2_000_000),
                       (summary_path,2_000_000),(result_path,15_000_000)):
        require(f.is_file() and not f.is_symlink() and
                0<f.stat().st_size<=maxbytes,
                'missing/oversized/unsafe existing Charging evidence: '+f.name)
    manifest=validate_manifest(json.loads(manifest_path.read_text('utf-8')))
    frame,_=approved_grid(archive)  # Whole original ZIP SHA and grid evidence.
    rows=validate_rows(input_path.read_bytes(),manifest,frame)
    summary=json.loads(summary_path.read_text('utf-8'))
    require(summary.get('schema_version')=='healthcar.g5_charging_current_new_input_result.v1'
            and summary.get('status')=='passed'
            and summary.get('trial_id')==manifest['trial_id']
            and summary.get('source_id')==manifest['source_id']
            and summary.get('completed_snapshots')==len(rows)
            and summary.get('normalized_results')==2*len(rows)
            and summary.get('original_grid_sha256_verified')==manifest['original_grid_sha256']
            and summary.get('input_sha256_verified')==manifest['input_sha256']
            and summary.get('original_charging_zip_sha256_verified')==manifest['original_charging_zip_sha256']
            and summary.get('frozen_model_member_sha256_verified')==manifest['frozen_model_member_sha256']
            and summary.get('result_jsonl_sha256')==file_sha(result_path)
            and summary.get('result_jsonl_bytes')==result_path.stat().st_size
            and summary.get('source_output_atomically_committed') is True
            and summary.get('g5_full_acceptance') is False
            and summary.get('g6_independent_ev_acceptance') is False,
            'Charging new-input summary/source/model/result binding mismatch')
    ref,total_archive=read_reference(archive,manifest['trial_id'])
    count=available=unavailable=notices=matched=0
    with result_path.open('rb') as results:
        for i,(original,task) in enumerate(
                (p for row in rows for p in ((row,'charging_current_response_monitoring'),
                                               (row,'charging_current_response_expectation')))):
            raw=results.readline()
            require(raw.endswith(b'\n'),'missing truncated Charging result event')
            event=json.loads(raw)
            require(event['task']==task and
                    event['identity']['asset_id']==manifest['asset_id'] and
                    event['identity']['source_id']==manifest['source_id'] and
                    event['scope']['fully_integrated'] is False and
                    event['physical_failure_probability'] is None and
                    event['status'] in ('available','unavailable'),
                    'Charging result source/task/fault scope mismatch at row '+str(i))
            key=(task,round(float(original['time_s']),9))
            require(round(float(event['timing']['as_of']),9)==key[1],
                    'Charging result time differs from source')
            if event['status']=='available':
                require(key in ref,'Charging model result not found in saved reference')
                assert_result_matches(event,ref.pop(key))
                matched+=1
                available+=1
            else:
                require(event['decision']['notification'] is False,
                        'unavailable record cannot be a research notification')
                unavailable+=1
            notices+=int(event['decision']['notification'])
            count+=1
        require(results.readline()==b'','Charging result contains extra source records')
    require(count==2*len(rows) and available==summary.get('available') and
            unavailable==summary.get('unavailable') and
            notices==summary.get('research_notifications'),
            'Charging current result counts differ from accepted source summary')
    return {
        'schema_version':'healthcar.g5_charging_current_original_reference_audit.v1',
        'status':'passed','trial_id':manifest['trial_id'],
        'original_charging_zip_sha256_verified':manifest['original_charging_zip_sha256'],
        'original_archived_monitoring_event_lines_checked':total_archive,
        'original_source_snapshots':len(rows),
        'result_events':count,
        'available_saved_frozen_events_matching':matched,
        'explicit_unavailable':unavailable,
        'research_notifications':notices,
        'result_sha256_verified':summary['result_jsonl_sha256'],
        'historical_same_source_replay_only':True,
        'independent_physical_ev_fault_validation':False,
        'g5_full_acceptance':False,
        'g6_independent_ev_acceptance':False,
    }


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-charging-zip',type=Path,required=True)
    p.add_argument('--prepared',type=Path,required=True)
    p.add_argument('--scored',type=Path,required=True)
    p.add_argument('--audit-output',type=Path,required=True)
    args=p.parse_args(argv)
    if args.audit_output.exists() or not args.audit_output.parent.is_dir():
        p.error('audit result must be a new file in an existing directory')
    try:
        result=audit(args.original_charging_zip,args.prepared,args.scored)
    except (ChargingSourceError,OSError,ValueError,TypeError,KeyError) as exc:
        result={'status':'failed','do_not_consume':True,
                'error':str(exc),'g5_full_acceptance':False}
    args.audit_output.write_text(
        json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
