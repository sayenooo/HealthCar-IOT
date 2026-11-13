"""Export a verified historical Charging trial 100ms prefix, no future labels."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from charging_current_source import (
    approved_grid,original_trial_rows,manifest_for,validate_rows,
    make_csv,sha,ChargingSourceError,require,
)


def prepare(original_zip,trial,output_dir,*,limit=None):
    out=Path(output_dir).resolve()
    require(not out.exists() and out.parent.is_dir(),
            'Charging producer output must be new')
    frame,_=approved_grid(original_zip)
    original=original_trial_rows(frame,trial)
    require(limit is None or (type(limit) is int and 1<=limit<=len(original)),
            'invalid original Charging prefix limit')
    rows=original if limit is None else original[:limit]
    source_csv=make_csv(rows)
    manifest=manifest_for(trial,sha(source_csv))
    validate_rows(source_csv,manifest,frame)
    receipt={
        'schema_version':'healthcar.g5_charging_current_source_preparation.v1',
        'status':'passed','trial_id':trial,
        'original_trial_completed_snapshots':len(original),
        'exported_chronological_prefix':len(rows),
        'original_100ms_grid_sha256_verified':manifest['original_grid_sha256'],
        'input_sha256':sha(source_csv),
        'future_current_targets_or_diagnosis_exported':False,
        'raw_recording_to_grid_preprocessing_redone':False,
        'independent_physical_ev_charging_fault_validation':False,
        'g5_full_acceptance':False,
    }
    out.mkdir(parents=False,exist_ok=False)
    try:
        with (out/'completed_current_voltage.csv').open('xb') as f:f.write(source_csv)
        (out/'manifest.json').write_text(
            json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        (out/'preparation_summary.json').write_text(
            json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (out/'preparation_summary.json').write_text(
            json.dumps({'status':'failed','do_not_consume':True})+'\n',encoding='utf-8')
        raise
    return receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-charging-zip',type=Path,required=True)
    parser.add_argument('--trial',required=True)
    parser.add_argument('--limit',type=int)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        result=prepare(args.original_charging_zip,args.trial,args.output_dir,limit=args.limit)
    except (OSError,ValueError,TypeError) as exc:
        print('CHARGING SOURCE INPUT BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
