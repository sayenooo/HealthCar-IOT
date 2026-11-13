"""Assemble only four independently source-verified original Thermal replay shards.

Each CUPx shard must have passed verify_thermal_saved_replay.py --asset CUPx.
The assembler does NOT execute model inference or claim five-component G5 PASS.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

VEHICLES={'CUP2':(27109,463),'CUP3':(6958,158),'CUP4':(34934,636),'CUP5':(21578,426)}
TOTAL_SNAPSHOTS=90579
TOTAL_SEGMENTS=1683
TOTAL_RECORDS=362316
EXPECTED_REFERENCES=169208
EXPECTED_QUALITY=36185
GRID_SHA='a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe'
# Independently calculated from SHA-pinned original archived references.
REFERENCE_BY_ASSET={'CUP2':43906,'CUP3':12043,'CUP4':64693,'CUP5':48566}
QUALITY_BY_ASSET={'CUP2':12743,'CUP3':3051,'CUP4':14229,'CUP5':6162}


class AssemblyError(ValueError):
    pass


def require(ok,reason):
    if not ok:
        raise AssemblyError(reason)


def assemble(source_dir,output_path,summary_path):
    source_dir=Path(source_dir).resolve()
    output_path=Path(output_path).resolve()
    summary_path=Path(summary_path).resolve()
    partial=output_path.with_name(output_path.name+'.partial')
    require(source_dir.is_dir() and not source_dir.is_symlink(),
            'missing verified shard directory')
    require(output_path!=summary_path and
            not any(x.exists() for x in (output_path,summary_path,partial)) and
            all(x.parent.is_dir() for x in (output_path,summary_path)) and
            not output_path.is_relative_to(source_dir) and
            not summary_path.is_relative_to(source_dir),
            'output/summary must be new and outside source shard directory')
    totals={'records':0,'snapshots':0,'segments':0,'matches':0,'quality':0,
            'available':0,'unavailable':0,'notifications':0}
    global_digest=hashlib.sha256()
    members=[]
    reference_source_sha=None
    with partial.open('xb') as target:
        for vehicle,(n_snapshots,n_segments) in VEHICLES.items():
            report_path=source_dir/(vehicle+'.summary.json')
            source_path=source_dir/(vehicle+'.results.jsonl')
            require(report_path.is_file() and source_path.is_file() and
                    not report_path.is_symlink() and not source_path.is_symlink(),
                    'missing unmodified verified source shard for '+vehicle)
            require(0 < report_path.stat().st_size <= 2_000_000,
                    'invalid report size for '+vehicle)
            report=json.loads(report_path.read_text('utf-8'))
            counts=report.get('runtime_counts')
            require(isinstance(counts,dict) and
                    report.get('all_passed') is True and
                    report.get('all_available_references_match') is True and
                    report.get('all_causal_feature_quality_states_match') is True and
                    report.get('selected_asset')==vehicle and
                    report.get('physical_vehicles')==1 and
                    report.get('input_snapshots')==n_snapshots and
                    report.get('recording_segments')==n_segments and
                    report.get('available_reference_records')==counts.get('reference_matches') and
                    report.get('source_sha256',{}).get(
                        'data/processed/thermal_grid_10s.parquet')==GRID_SHA and
                    counts.get('records')==4*n_snapshots and
                    report.get('numeric_atol')==1e-9,
                    'source shard failed scoped acceptance for '+vehicle)
            require(report['available_reference_records']==REFERENCE_BY_ASSET[vehicle]
                    and report['legacy_input_quality_records']==QUALITY_BY_ASSET[vehicle],
                    'per-asset original Thermal reference/quality coverage mismatch: '+vehicle)
            require(report.get('legacy_input_quality_records')==
                    sum(v for k,v in counts.items() if k.startswith('input_'))-
                    counts.get('input_ok',0),
                    'source quality count mismatch for '+vehicle)
            if reference_source_sha is None:
                reference_source_sha=report['source_sha256']
            else:
                require(report['source_sha256']==reference_source_sha,
                        'inconsistent source/model provenance between original vehicle shards')
            expected_sha=report.get('runtime_sha256')
            require(isinstance(expected_sha,str) and len(expected_sha)==64 and
                    all(x in '0123456789abcdef' for x in expected_sha),
                    'invalid source result hash declaration')
            source_digest=hashlib.sha256()
            source_count=0
            source_available=source_unavailable=source_notices=0
            with source_path.open('rb') as original:
                for line in original:
                    require(line.endswith(b'\n') and len(line)<65536,
                            'invalid event JSONL encoding/size: '+vehicle)
                    event=json.loads(line)
                    require(event['identity']['asset_id']==vehicle and
                            event['identity']['source_id'].startswith('TUM_UDS_'+vehicle+'_') and
                            event['scope']['fully_integrated'] is False and
                            event['physical_failure_probability'] is None and
                            event['status'] in ('available','unavailable'),
                            'source/result identity or status mismatch: '+vehicle)
                    source_available+=int(event['status']=='available')
                    source_unavailable+=int(event['status']=='unavailable')
                    source_notices+=int(event['decision']['notification'])
                    source_digest.update(line)
                    global_digest.update(line)
                    target.write(line)
                    source_count+=1
            require(source_digest.hexdigest()==expected_sha and
                    source_count==counts['records'] and
                    source_available==counts.get('available') and
                    source_unavailable==counts.get('unavailable') and
                    source_notices==counts.get('notifications'),
                    'modified or incomplete source shard: '+vehicle)
            for metric,value in (('records',source_count),
                                 ('snapshots',n_snapshots),('segments',n_segments),
                                 ('matches',counts['reference_matches']),
                                 ('quality',report['legacy_input_quality_records']),
                                 ('available',source_available),
                                 ('unavailable',source_unavailable),
                                 ('notifications',source_notices)):
                totals[metric]+=value
            members.append({'asset_id':vehicle,'source_sha256_verified':expected_sha,
                            'records':source_count,
                            'reference_matches':counts['reference_matches']})
        require(totals['snapshots']==TOTAL_SNAPSHOTS and
                totals['segments']==TOTAL_SEGMENTS and
                totals['records']==TOTAL_RECORDS and
                totals['matches']==EXPECTED_REFERENCES and
                totals['quality']==EXPECTED_QUALITY and
                totals['available']+totals['unavailable']==TOTAL_RECORDS,
                'incomplete four-vehicle original Thermal aggregate')
        target.flush()
        os.fsync(target.fileno())
    os.replace(partial,output_path)
    summary={
        'schema_version':'healthcar.g5_thermal_sharded_original_verified.v1',
        'status':'passed',
        'four_original_source_shards_verified':True,
        'original_grid_sha256_verified':GRID_SHA,
        'recording_vehicles':len(VEHICLES),
        'counts':totals,
        'assembled_result_sha256':global_digest.hexdigest(),
        'assembled_result_bytes':output_path.stat().st_size,
        'shards':members,
        'scoped_original_historical_replay_only':True,
        'full_five_component_g5_passed':False,
        'independent_ev_physical_fault_validation':False,
    }
    with summary_path.open('x',encoding='utf8') as writer:
        json.dump(summary,writer,ensure_ascii=False,allow_nan=False,indent=2)
        writer.write('\n')
    return summary


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--shard-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--summary',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        result=assemble(args.shard_dir,args.output,args.summary)
    except (AssemblyError,ValueError,OSError,KeyError,TypeError,UnicodeError) as exc:
        print('THERMAL SHARD ASSEMBLY BLOCKED:',exc,
              file=__import__('sys').stderr)
        return 1
    print(json.dumps({k:v for k,v in result.items() if k!='shards'},indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
