"""Read-only original-source verification of six completed PRONOSTIA G5 runs.

Rejects tampered streams/inputs, false summary flags and divergence from
archived frozen Motor event results; no model fitting or model execution.
"""
import argparse
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'), str(ROOT/'components/motor/scripts'),str(ROOT/'scripts')]
from run_pronostia_new_input import (
    CARDS, SOURCE_TABLE, sha, sha_file, safe_zip, verified_member,
    load_input, ORIGINAL_ZIP_SHA, MotorNewInputError
)
from healthcar.component_results import adapt_result

EVENT_MEMBER='results/models/motor_events.jsonl'
ABS_TOL=1e-9


def require(ok,why):
    if not ok: raise MotorNewInputError(why)


def exact_shape_close(actual, expected, path='result'):
    if isinstance(expected,dict):
        require(isinstance(actual,dict) and set(actual)==set(expected),
                path+': changed event structure')
        for k in expected:exact_shape_close(actual[k],expected[k],path+'.'+k)
    elif isinstance(expected,list):
        require(isinstance(actual,list) and len(actual)==len(expected),
                path+': changed list length')
        for i,(x,y) in enumerate(zip(actual,expected)):
            exact_shape_close(x,y,path+'['+str(i)+']')
    elif isinstance(expected,bool):
        require(type(actual) is bool and actual==expected,path+': changed bool')
    elif isinstance(expected,(int,float)):
        require(isinstance(actual,(int,float)) and not isinstance(actual,bool) and
                math.isfinite(actual) and math.isfinite(expected) and
                math.isclose(actual,expected,rel_tol=0,abs_tol=ABS_TOL),
                path+': changed numeric result')
    else:
        require(type(actual) is type(expected) and actual==expected,
                path+': changed metadata/decision')


def secure_json(path):
    require(path.is_file() and not path.is_symlink() and
            0<path.stat().st_size<2_000_000,
            'missing/unsafe original-source run summary: '+path.name)
    data=json.loads(path.read_text('utf-8'))
    require(isinstance(data,dict),'invalid report object')
    return data


def audit(archive,root):
    archive,root=Path(archive).resolve(),Path(root).resolve()
    require(root.is_dir() and not root.is_symlink(),'missing private result directory')
    with safe_zip(archive) as z:
        evidence=json.loads(z.read('HealthCar_Motor/EVIDENCE_SHA256.json'))
        ref=verified_member(z,EVENT_MEMBER,evidence,12_000_000)
    expected={}
    for line in ref.splitlines():
        event=json.loads(line)
        if event['task']!='future_vibration_indicator':continue
        normalized=adapt_result(event)
        key=(normalized['identity']['asset_id'],normalized['identity']['source_id'],
             normalized['timing']['as_of'])
        require(key not in expected,'duplicate historical Motor-B reference')
        expected[key]=normalized
    baseline_reference_count=len(expected)
    summary=[]
    for bearing in [roles['test'][0] for roles in CARDS[1]['split']]:
        generated=root/(bearing+'_input')
        scored=root/(bearing+'_scored')
        require(generated.is_dir() and scored.is_dir() and
                not generated.is_symlink() and not scored.is_symlink(),
                'missing input and scored folder: '+bearing)
        declaration,rows=load_input(generated/'manifest.json',
                                    generated/'completed_features.csv',archive)
        report=secure_json(scored/'summary.json')
        stream=scored/'pronostia_new_input_results.jsonl'
        require(stream.is_file() and not stream.is_symlink(),
                'missing scored JSONL for '+bearing)
        require(report.get('status')=='passed' and
                report.get('bearing_id')==bearing and
                report.get('records')==len(rows) and
                report.get('source_csv_sha256_verified')==declaration['input_sha256'] and
                report.get('original_source_table_sha256_verified')==
                    declaration['source_feature_table_sha256'] and
                report.get('original_frozen_model_sha256_verified')==
                    declaration['frozen_model_member_sha256'] and
                report.get('result_jsonl_sha256')==sha_file(stream) and
                report.get('raw_waveforms_independently_reprocessed') is False and
                report.get('g5_full_acceptance') is False and
                report.get('g6_independent_ev_acceptance') is False,
                'source-bound Motor-B score report does not attest the input')
        events=[json.loads(line) for line in stream.read_text('utf-8').splitlines()]
        require(len(events)==len(rows),'forecast output record count mismatch: '+bearing)
        available=unavailable=0
        for row,result in zip(rows,events):
            require(result['identity']['asset_id']==declaration['asset_id'] and
                    result['identity']['source_id']==row['source_file'] and
                    result['task']=='future_vibration_indicator' and
                    result['scope']['fully_integrated'] is False and
                    result['physical_failure_probability'] is None,
                    'source/asset/task/fault identity changed')
            if result['status']=='available':
                available+=1
                key=(result['identity']['asset_id'],result['identity']['source_id'],
                     result['timing']['as_of'])
                require(key in expected,'unrecognized original reference prediction')
                exact_shape_close(result,expected.pop(key),bearing)
            else:
                unavailable+=1
                require(result['status']=='unavailable' and
                        result['unavailable_reason']=='insufficient_valid_history' and
                        result['prediction']['value'] is None and
                        result['decision']['notification'] is False,
                        'invalid source warmup or source time gap semantics')
        require(available==report.get('available') and
                unavailable==report.get('unavailable'),
                'Motor-B summary availability count differs')
        summary.append({
            'bearing':bearing,'completed_records':len(events),
            'reference_predictions_matched':available,
            'warmup_or_gap_unavailable':unavailable,
            'event_fields_match_original_reference':True
        })
    require(not expected,
            'missing original PRONOSTIA reference events: '+str(len(expected)))
    return {
        'schema_version':'healthcar.g5_pronostia_original_source_audit.v1',
        'status':'passed',
        'source':'verified_original_Motor_lab_heldout_PRONOSTIA',
        'original_motor_zip_sha256_verified':ORIGINAL_ZIP_SHA,
        'bearings':len(summary),
        'completed_source_records':sum(r['completed_records'] for r in summary),
        'original_reference_predictions_matched':sum(r['reference_predictions_matched'] for r in summary),
        'reference_predictions_expected':baseline_reference_count,
        'explicit_unavailable_records':sum(r['warmup_or_gap_unavailable'] for r in summary),
        'all_archived_reference_events_reconciled':True,
        'future_targets_not_used_for_inference':True,
        'raw_waveform_provenance_independently_verified':False,
        'physically_independent_ev_validation':False,
        'g5_full_acceptance':False,
        'g6_independent_ev_acceptance':False,
        'per_bearing':summary,
    }


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-motor-zip',type=Path,required=True)
    p.add_argument('--existing-run-root',type=Path,required=True)
    p.add_argument('--audit-output',type=Path,required=True)
    a=p.parse_args(argv)
    require(not a.audit_output.exists() and a.audit_output.parent.is_dir(),
            'choose a fresh audit report path')
    try:
        report=audit(a.original_motor_zip,a.existing_run_root)
    except (OSError,ValueError,TypeError,KeyError) as exc:
        report={'status':'failed','do_not_consume':True,
                'reason':str(exc),'g5_full_acceptance':False}
    a.audit_output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='per_bearing'},indent=2))
    return 0 if report['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
