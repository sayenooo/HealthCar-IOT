"""Prepare a source-verifiable PRONOSTIA completed-feature prefix, no future target."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_pronostia_new_input import (
    archived_features, fold_of_bearing, ordered_bearing_rows, make_manifest,
    COLUMNS, INPUT_FEATURES, MAX_RECORDS, validate_feature_csv,
    MotorNewInputError, require, sha,
)


def prepare(original_zip,bearing,output_dir,*,limit=None):
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'choose a fresh PRONOSTIA input output directory')
    fold=fold_of_bearing(bearing)
    source,source_hash,evidence=archived_features(original_zip)
    original=ordered_bearing_rows(source,bearing)
    require(limit is None or (type(limit) is int and 1<=limit<=min(MAX_RECORDS,len(original))),
            'invalid chronological prefix length')
    prefix=original if limit is None else original[:limit]
    target=StringIO(newline='')
    writer=csv.DictWriter(target,fieldnames=list(COLUMNS),lineterminator='\n')
    writer.writeheader()
    for row in prefix:
        writer.writerow({
            k:(format(float(row[k]),'.17g') if k in INPUT_FEATURES or
               k in ('elapsed_s',) else str(row[k]))
            for k in COLUMNS
        })
    raw=target.getvalue().encode('utf-8')
    model_name=f'results/models/B_fold{fold}.joblib'
    manifest=make_manifest(bearing,source_hash,sha(raw),evidence[model_name])
    validate_feature_csv(raw,manifest,source) # fail closed before writing outputs
    audit={
        'schema_version':'healthcar.g5_pronostia_source_preparation.v1',
        'status':'passed',
        'bearing_id':bearing,'heldout_model_fold':fold,
        'original_source_feature_table_sha256':source_hash,
        'input_csv_sha256':sha(raw),
        'source_completed_records_for_bearing':len(original),
        'chronological_prefix_records_exported':len(prefix),
        'frozen_model_sha256':evidence[model_name],
        'future_vibration_truth_exported':False,
        'causal_features_only':True,
        'raw_waveform_extraction_verified':False,
        'independent_road_EV_fault_validation':False,
        'g5_full_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'completed_features.csv').open('xb') as f:f.write(raw)
        (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        (output/'preparation_summary.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'preparation_summary.json').write_text(
            json.dumps({'status':'failed','do_not_consume':True})+'\n',encoding='utf-8')
        raise
    return audit


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-motor-zip',type=Path,required=True)
    p.add_argument('--bearing',required=True)
    p.add_argument('--limit',type=int)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args(argv)
    try:
        summary=prepare(a.original_motor_zip,a.bearing,a.output_dir,limit=a.limit)
    except (OSError,ValueError,TypeError) as exc:
        print('PRONOSTIA INPUT PREPARATION BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(summary,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
