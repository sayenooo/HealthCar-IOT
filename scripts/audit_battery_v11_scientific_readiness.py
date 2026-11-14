"""Byte-bound, read-only audit of official frozen v11 development gates.

Never scores new cars, trains or deserializes models. Passing this audit
means the development evidence is internally consistent, NOT that physical
EV failures have been independently validated.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path

PROFILES = {'brand1':198,'brand2':49,'brand3':100}
PRIMARY = 'all'
BASE = Path('components/battery/ev_validation/reports/experiments/20261105_feature_augmentation_v11')

class ReadinessError(ValueError):
    pass

def require(condition, reason):
    if not condition:
        raise ReadinessError(reason)

def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as source:
        while part:=source.read(1<<20):
            h.update(part)
    return h.hexdigest()

def read_json(path):
    p=Path(path)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<4*1024*1024,
            'official v11 JSON evidence missing or unsafe')
    obj=json.loads(p.read_text(encoding='utf-8'))
    require(isinstance(obj,dict),'unexpected source JSON layout')
    return obj

def evaluate(root):
    repo=Path(root)
    base=repo/BASE
    evidence=read_json(base/'EVIDENCE_SHA256.json')
    summary_file=base/'summary.json'
    require(isinstance(evidence.get('summary.json'),str) and
            sha256(summary_file)==evidence['summary.json'],
            'frozen original v11 summary SHA256 mismatch')
    summary=read_json(summary_file)
    require(summary.get('status')=='NESTED_DEVELOPMENT_ONLY' and
            summary.get('source_evs')==347 and
            summary.get('primary_policy')==PRIMARY and
            summary.get('full_battery_ev_validation_passed') is False and
            summary.get('independent_final_test') is False,
            'not the original frozen development-only status')
    rows=summary.get('results')
    require(isinstance(rows,list),'original source metric rows missing')
    primary=[r for r in rows if isinstance(r,dict) and r.get('policy')==PRIMARY]
    require(len(primary)==3 and {r.get('source') for r in primary}==set(PROFILES),
            'primary-policy profile inventory inconsistent')
    results=[]
    for rec in sorted(primary,key=lambda r:r['source']):
        profile=rec['source']
        tn,fp,fn,tp=[rec.get(k) for k in ('TN','FP','FN','TP')]
        require(all(type(v) is int and v>=0 for v in (tn,fp,fn,tp)) and
                tn+fp+fn+tp==PROFILES[profile] and tp+fn>0 and tn+fp>0 and
                rec.get('evs')==PROFILES[profile],
                'frozen confusion matrix or vehicle denominator inconsistent')
        recall=tp/(tp+fn)
        fpr=fp/(tn+fp)
        prevalence=(tp+fn)/PROFILES[profile]
        require(all(type(rec.get(k)) in (int,float) and math.isfinite(rec[k])
                    for k in ('recall','fpr','prevalence','auc','AP')) and
                abs(recall-rec['recall'])<1e-12 and
                abs(fpr-rec['fpr'])<1e-12 and
                abs(prevalence-rec['prevalence'])<1e-12,
                'published v11 source metrics do not match confusion matrix')
        gates={
            'auc_ge_0_75':rec['auc']>=.75,
            'fault_recall_ge_0_70':recall>=.70-1e-12,
            'fpr_le_0_10':fpr<=.10,
            'ap_gt_fault_share':rec['AP']>prevalence,
        }
        passed=all(gates.values())
        require(rec.get('gates_met') is passed,
                'frozen gates_met flag disagrees with actual predeclared thresholds')
        results.append({'source':profile,'vehicles':PROFILES[profile],
                        'positive_vehicles':tp+fn,'negative_vehicles':tn+fp,
                        'recall':recall,'fpr':fpr,'auc':rec['auc'],'AP':rec['AP'],
                        'prevalence':prevalence,'gates':gates,
                        'development_gates_met':passed})
    every=all(x['development_gates_met'] for x in results)
    require(summary.get('all_profile_primary_gates_met') is every,
            'frozen global development-gate flag inconsistent')
    return {'status':('DEVELOPMENT_GATES_MET_EXTERNAL_VALIDATION_STILL_OPEN'
                      if every else 'DEVELOPMENT_GATES_NOT_ALL_MET_EXTERNAL_VALIDATION_OPEN'),
            'source_summary_sha256':evidence['summary.json'],
            'development_vehicle_count':347,'primary_policy':PRIMARY,
            'source_profile_count':3,'profiles':results,
            'all_development_gates_met':every,
            'failed_profiles':[r['source'] for r in results if not r['development_gates_met']],
            'independent_external_evs_scored':0,
            'external_physical_ev_validation_passed':False,
            'frozen_models_refitted_by_this_audit':False,
            'saved_candidate_files_checked_by_this_audit':False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    a=p.parse_args(argv)
    try:
        result=evaluate(a.repo);code=0
    except (ReadinessError,OSError,ValueError,KeyError,TypeError) as exc:
        result={'status':'BLOCKED_INVALID_FROZEN_EVIDENCE',
                'error_type':type(exc).__name__,
                'reason':str(exc) if type(exc) is ReadinessError else None,
                'external_physical_ev_validation_passed':False}
        code=2
    print(json.dumps(result,indent=2,sort_keys=True))
    return code

if __name__=='__main__':
    raise SystemExit(main())
