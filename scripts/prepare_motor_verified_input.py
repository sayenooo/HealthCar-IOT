"""Prepare a NEW label-free Motor Paderborn completed-feature CSV from frozen source.

Only archived published LABORATORY features, not regenerated raw waveforms,
new EV drives, failure probabilities or independent validation.
"""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_motor_new_input import (
    COLUMNS, ORIGINAL_ZIP_SHA, archived_feature_table, fold_of_bearing,
    manifest_for, sha, MotorNewInputError, require,
)


def prepare(original_zip,bearing,output_dir,*,limit=None):
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'choose a new Motor input output directory')
    fold=fold_of_bearing(bearing)
    require(limit is None or (type(limit) is int and 1<=limit<=1000),
            'limit must be 1..1000 or omitted')
    source,source_sha=archived_feature_table(original_zip)
    part=source.loc[source.bearing_id==bearing].copy()
    require(not part.empty,'Motor bearing has no original completed features')
    part['clock_order']=__import__('pandas').to_datetime(
        part.source_datetime,format='%d.%m.%Y %H:%M:%S',errors='raise')
    part=part.sort_values(['clock_order','source_member'],kind='stable')
    if limit is not None:
        part=part.head(limit)
    memory=StringIO(newline='')
    writer=csv.DictWriter(memory,fieldnames=list(COLUMNS),lineterminator='\n')
    writer.writeheader()
    for row in part.to_dict('records'):
        writer.writerow({name: (
            format(float(row[name]),'.17g') if name not in (
                'bearing_id','condition_id','source_member','source_datetime'
            ) else row[name]
        ) for name in COLUMNS})
    encoded=memory.getvalue().encode('utf-8')
    manifest=manifest_for(bearing,source_sha,sha(encoded))
    info={
        'status':'passed',
        'schema_version':'healthcar.g5_motor_paderborn_source_preparation.v1',
        'source':'original_Paderborn_lab_feature_table',
        'bearing_id':bearing,'heldout_fold':fold,
        'source_completed_records':len(source[source.bearing_id==bearing]),
        'exported_records':len(part),
        'subset_of_original_source':len(part)<len(source[source.bearing_id==bearing]),
        'original_package_sha256_verified':ORIGINAL_ZIP_SHA,
        'verified_source_table_sha256':source_sha,
        'output_csv_sha256':sha(encoded),
        'source_waveform_features_recomputed_from_raw':False,
        'independent_EV_fault_validation':False,
        'g5_full_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'completed_features.csv').open('xb') as f:f.write(encoded)
        (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        (output/'preparation_summary.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'preparation_summary.json').write_text(json.dumps({'status':'failed','do_not_consume':True})+'\n')
        raise
    return info


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-motor-zip',type=Path,required=True)
    p.add_argument('--bearing',required=True)
    p.add_argument('--limit',type=int,default=None)
    p.add_argument('--output-dir',type=Path,required=True)
    args=p.parse_args(argv)
    try:
        result=prepare(args.original_motor_zip,args.bearing,args.output_dir,limit=args.limit)
    except (OSError,ValueError,TypeError) as exc:
        print('MOTOR INPUT PREPARATION BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
