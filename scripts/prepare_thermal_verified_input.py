"""Prepare an original-source-authenticated CUPRA 10s session prefix, target-free."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from run_thermal_new_input import (
    COLUMNS, ThermalInputError, verified_grid, ordered_source, encode_source_field,
    manifest_for, decode_input, require, sha,
)


def prepare(original_zip, asset, session, output_dir, *, limit=None):
    output=Path(output_dir).resolve()
    require(not output.exists() and output.parent.is_dir(),
            'Thermal source input requires a new output directory')
    grid,grid_hash=verified_grid(original_zip)
    original=ordered_source(grid,asset,session)
    require(limit is None or (type(limit) is int and 1<=limit<=len(original)),
            'Thermal source prefix size out of range')
    rows=original if limit is None else original[:limit]
    memory=StringIO(newline='')
    writer=csv.DictWriter(memory,fieldnames=list(COLUMNS),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({field:encode_source_field(field,row[field]) for field in COLUMNS})
    input_bytes=memory.getvalue().encode('utf-8')
    declaration=manifest_for(asset,session,grid_hash,sha(input_bytes))
    decode_input(input_bytes,declaration,grid)
    receipt={
        'schema_version':'healthcar.g5_thermal_source_preparation.v1',
        'status':'passed','asset_id':asset,'session_id':session,
        'source_completed_snapshots':len(original),
        'exported_chronological_prefix_snapshots':len(rows),
        'source_grid_sha256_verified':grid_hash,
        'input_csv_sha256':sha(input_bytes),
        'future_observations_or_targets_exported':False,
        'raw_data_grid_recomputed_from_primary_ev_signals':False,
        'independent_ev_fault_validation':False,
        'g5_full_acceptance':False,
    }
    output.mkdir(parents=False,exist_ok=False)
    try:
        with (output/'completed_snapshots.csv').open('xb') as dest:dest.write(input_bytes)
        (output/'manifest.json').write_text(
            json.dumps(declaration,indent=2)+'\n',encoding='utf-8')
        (output/'preparation_summary.json').write_text(
            json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    except OSError:
        (output/'preparation_summary.json').write_text(
            json.dumps({'status':'failed','do_not_consume':True})+'\n')
        raise
    return receipt


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--original-thermal-zip',type=Path,required=True)
    p.add_argument('--asset',required=True)
    p.add_argument('--session',required=True)
    p.add_argument('--limit',type=int)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args(argv)
    try: result=prepare(a.original_thermal_zip,a.asset,a.session,a.output_dir,limit=a.limit)
    except (OSError,ValueError,TypeError) as exc:
        print('THERMAL INPUT PREPARATION BLOCKED: '+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
