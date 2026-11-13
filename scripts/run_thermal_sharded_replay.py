"""Four independently verified original Thermal CUPRA shards in one command.

This is an optional offline research replay, NOT a full five-source G5 run.
No future-target leakage, physical fault claims, or individual asset merging.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from assemble_thermal_verified_shards import assemble, VEHICLES


class ShardedReplayError(ValueError):
    pass


def run(archive_root,output_dir,*,per_asset_timeout=1800,subprocess_runner=subprocess.run,
        assembler=assemble):
    source=Path(archive_root).resolve()
    output=Path(output_dir).resolve()
    if (type(per_asset_timeout) is not int or
            not 1<=per_asset_timeout<=1800 or
            not source.is_dir() or source.is_symlink() or
            not output.parent.is_dir() or output.exists() or
            output.is_relative_to(source) or source.is_relative_to(output)):
        raise ShardedReplayError('source path, fresh output directory or per-asset timeout invalid')
    output.mkdir(parents=False,exist_ok=False)
    shards=output/'shards'
    shards.mkdir()
    logs=output/'logs'
    logs.mkdir()
    stage_results=[]
    receipt={
        'schema_version':'healthcar.g5_thermal_four_source_shards_runner.v1',
        'status':'failed','do_not_consume':True,
        'original_source_vehicle_count':len(VEHICLES),
        'full_five_component_g5_passed':False,
        'independent_ev_fault_validation':False,
        'stages':stage_results,
    }
    started=time.perf_counter()
    try:
        for asset in VEHICLES:
            cmd=[
                sys.executable,str(ROOT/'scripts/verify_thermal_saved_replay.py'),
                '--package-root',str(source),
                '--asset',asset,
                '--output',str(shards/(asset+'.summary.json')),
                '--runtime-output',str(shards/(asset+'.results.jsonl')),
            ]
            with (logs/(asset+'.log')).open('x',encoding='utf8') as log:
                try:
                    finished=subprocess_runner(
                        cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                        timeout=per_asset_timeout,check=False)
                    code=finished.returncode
                except subprocess.TimeoutExpired:
                    code=None
            stage_results.append({
                'asset_id':asset,
                'status':'passed' if code==0 else 'failed',
                'exit_code':code,
            })
            if code!=0:
                raise ShardedReplayError('original source shard failed or timed out: '+asset)
        aggregate=assembler(
            shards,output/'thermal_runtime_results.jsonl',
            output/'thermal_aggregate.json')
        if (aggregate['status']!='passed' or
                aggregate['counts']['records']!=362316 or
                aggregate['counts']['matches']!=169208 or
                aggregate['recording_vehicles']!=4):
            raise ShardedReplayError('incomplete source-bound Thermal aggregate')
        receipt.update(
            status='passed',do_not_consume=False,
            thermal_results_sha256=aggregate['assembled_result_sha256'],
            thermal_results=aggregate['counts']['records'],
            original_reference_matches=aggregate['counts']['matches'],
            recording_segments=aggregate['counts']['segments'],
        )
    except (ValueError,TypeError,OSError,KeyError,subprocess.SubprocessError) as exc:
        receipt['error']=str(exc)
    finally:
        receipt['wall_seconds']=round(time.perf_counter()-started,3)
        (output/'summary.json').write_text(
            json.dumps(receipt,indent=2,allow_nan=False)+'\n',encoding='utf8')
    return receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-root',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--per-asset-timeout',type=int,default=1800)
    args=parser.parse_args(argv)
    try:
        result=run(args.package_root,args.output_dir,
                   per_asset_timeout=args.per_asset_timeout)
    except ShardedReplayError as exc:
        parser.error(str(exc))
    print(json.dumps({k:v for k,v in result.items() if k!='stages'},indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
