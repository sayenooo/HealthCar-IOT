"""Prepare label-free source-verified IGBT capture prefix, no future target."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_inverter_new_input import (
    COLUMNS, NUMERICAL, METADATA, original_cohort,
    session_records, manifest_for, decode_and_verify,
    InverterNewInputError, require, sha,
)

def prepare(archive,device,session,output_dir,*,limit=None):
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'choose a new Inverter source input folder')
    cohort,source_hash=original_cohort(archive)
    originals=session_records(cohort,device,session)
    require(limit is None or (type(limit) is int and 1<=limit<=len(originals)),
            'incompatible original IGBT session prefix length')
    rows=originals if limit is None else originals[:limit]
    target=StringIO(newline='')
    writer=csv.DictWriter(target,fieldnames=list(COLUMNS),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        encoded={}
        for field in COLUMNS:
            if field=='switching_capture':
                encoded[field]='True' if bool(row[field]) else 'False'
            elif field in ('capture_index',):
                encoded[field]=str(int(row[field]))
            elif field in ('epoch','setting_epoch',*NUMERICAL):
                encoded[field]=format(float(row[field]),'.17g')
            else:
                encoded[field]=str(row[field])
        writer.writerow(encoded)
    csv_bytes=target.getvalue().encode('utf-8')
    manifest=manifest_for(device,session,source_hash,sha(csv_bytes))
    decode_and_verify(csv_bytes,manifest,cohort)
    summary={
        'schema_version':'healthcar.g5_inverter_source_preparation.v1',
        'status':'passed','device_id':device,'session_id':session,
        'original_records':len(originals),'exported_records':len(rows),
        'source_table_sha256_verified':source_hash,
        'input_csv_sha256':sha(csv_bytes),
        'raw_waveform_features_recomputed':False,
        'future_targets_exported':False,
        'physical_EV_failure_validated':False,
        'g5_full_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'completed_captures.csv').open('xb') as f:f.write(csv_bytes)
        (output/'manifest.json').write_text(
            json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        (output/'preparation_summary.json').write_text(
            json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'preparation_summary.json').write_text(
            json.dumps({'status':'failed','do_not_consume':True})+'\n',encoding='utf-8')
        raise
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-inverter-zip',type=Path,required=True)
    p.add_argument('--device',required=True)
    p.add_argument('--session',required=True)
    p.add_argument('--limit',type=int,default=None)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args(argv)
    try: result=prepare(a.original_inverter_zip,a.device,a.session,a.output_dir,limit=a.limit)
    except (InverterNewInputError,OSError,ValueError,TypeError) as exc:
        print('G5 INVERTER PREPARATION BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
