"""Attested Charging 100ms input -> genuine frozen two-task current runtime.

Historical OSF controlled power-quality test recordings ONLY. Never infer
vehicle battery faults, charger physical failure or independent holdout status.
"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys

import joblib

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts'),str(ROOT/'components/charging/scripts')]
from charging_current_source import (
    ChargingSourceError,MAX_CSV,approved_grid,manifest_for,validate_manifest,
    validate_rows,original_member,sha,
    require,SOURCES,
)
from charging_runtime import ChargingCurrentRuntime
from healthcar.g5_streaming import JsonlStream


def original_model(archive,fold):
    require(type(fold) is int and fold in (0,1,2,3),
            'unsupported original Charging heldout model fold')
    member=f'results/monitoring/models/fold{fold}.joblib'
    content=original_member(archive,member,12_000_000)
    try:artifact=joblib.load(BytesIO(content))
    except Exception as exc:
        raise ChargingSourceError('original SHA-verified Charging model could not load') from exc
    require(isinstance(artifact,dict),'invalid frozen Charging model structure')
    return artifact,sha(content)


def run(manifest_path,input_path,original_zip,output_dir,*,model_loader=original_model):
    m=Path(manifest_path)
    inp=Path(input_path)
    out=Path(output_dir).resolve()
    require(not out.exists() and out.parent.is_dir(),
            'Charging scored destination must be fresh')
    require(m.is_file() and not m.is_symlink() and
            0<m.stat().st_size<32768,
            'missing or unsafe Charging source manifest')
    require(inp.is_file() and not inp.is_symlink() and
            0<inp.stat().st_size<=MAX_CSV,
            'missing or oversized Charging completed input')
    try:declared=json.loads(m.read_text('utf-8'))
    except (ValueError,UnicodeError) as exc:
        raise ChargingSourceError('invalid Charging input manifest JSON') from exc
    declaration=validate_manifest(declared)
    original,_=approved_grid(original_zip)
    rows=validate_rows(inp.read_bytes(),declaration,original)
    model,modelsha=model_loader(original_zip,declaration['heldout_fold'])
    require(modelsha==declaration['frozen_model_member_sha256'],
            'loaded Charging frozen model digest does not match manifest')

    out.mkdir(parents=False,exist_ok=False)
    availability={'available':0,'unavailable':0}
    quality={}
    notifications=0
    try:
        runtime=ChargingCurrentRuntime(declaration['trial_id'],model)
        with JsonlStream(out/'charging_current_results.jsonl') as stream:
            for row in rows:
                batch=runtime.step(row)
                quality[batch['input_quality']]=quality.get(batch['input_quality'],0)+1
                for kind,task in (
                        ('monitoring','charging_current_response_monitoring'),
                        ('expectation','charging_current_response_expectation')):
                    event=batch[kind]
                    require(event['task']==task and
                            event['identity']['asset_id']==declaration['asset_id'] and
                            event['identity']['source_id']==declaration['source_id'] and
                            event['scope']['fully_integrated'] is False and
                            event['physical_failure_probability'] is None and
                            event['status'] in ('available','unavailable'),
                            'invalid Charging result source/task/fault scope')
                    availability[event['status']]+=1
                    notifications+=int(event['decision']['notification'])
                    stream.write(event)
            attestation=stream.finish(2*len(rows))
    except Exception as exc:
        (out/'failure.json').write_text(json.dumps({
            'status':'failed','do_not_consume':True,
            'error':'Charging source or model failed before accepted summary',
            'g5_full_acceptance':False,
        })+'\n',encoding='utf-8')
        raise ChargingSourceError('no accepted frozen Charging model result') from exc
    summary={
        'schema_version':'healthcar.g5_charging_current_new_input_result.v1',
        'status':'passed',
        'trial_id':declaration['trial_id'],
        'source_id':declaration['source_id'],
        'completed_snapshots':len(rows),
        'normalized_results':attestation['count'],
        'available':availability['available'],
        'unavailable':availability['unavailable'],
        'research_notifications':notifications,
        'input_quality_states':quality,
        'original_grid_sha256_verified':declaration['original_grid_sha256'],
        'input_sha256_verified':declaration['input_sha256'],
        'original_charging_zip_sha256_verified':declaration['original_charging_zip_sha256'],
        'frozen_model_member_sha256_verified':modelsha,
        'result_jsonl_sha256':attestation['sha256'],
        'result_jsonl_bytes':attestation['bytes'],
        'source_output_atomically_committed':True,
        'charging_session_technical_risk_included':False,
        'physical_ev_battery_or_charger_failure_probability':False,
        'independent_ev_fault_validation':False,
        'g5_full_acceptance':False,
        'g6_independent_ev_acceptance':False,
    }
    with (out/'summary.json').open('x',encoding='utf-8') as f:
        json.dump(summary,f,indent=2,allow_nan=False)
        f.write('\n')
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--original-charging-zip',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args(argv)
    try:answer=run(args.manifest,args.input,args.original_charging_zip,args.output_dir)
    except (ChargingSourceError,OSError,ValueError,TypeError) as exc:
        print('CHARGING G5 CURRENT INPUT BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(answer,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
