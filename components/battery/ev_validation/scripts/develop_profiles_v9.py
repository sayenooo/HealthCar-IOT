"""Operating-point-first candidate selection from cached nested development scores."""
import hashlib,json
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score
import develop_profiles_v7 as engine
import develop_profiles_v8 as models

ROOT=engine.ROOT
BASE=ROOT/'reports/experiments/20261029_profile_v8_regularized'
OUT=ROOT/'reports/experiments/20261029_profile_v9_operating_point'

def rank_candidates(inner):
    rows=[]
    for method,g in inner.groupby('method'):
        fprs=[];aucs=[];aps=[];pa=[]
        for _,q in g.groupby('inner'):
            fprs.append(float(q.loc[q.label==0,'predicted_anomaly'].mean()))
            aucs.append(float(roc_auc_score(q.label,q.score)))
            aps.append(float(average_precision_score(q.label,q.score)))
            pa.append(float(roc_auc_score(q.label,q.score,max_fpr=.1)))
        fpr=float(g.loc[g.label==0,'predicted_anomaly'].mean())
        recall=float(g.loc[g.label==1,'predicted_anomaly'].mean())
        auc=float(np.mean(aucs));ap=float(np.mean(aps));prev=float(g.label.mean())
        feasible=fpr<=.1 and auc>=.75 and ap>prev
        violation=max(fpr-.1,0)+max(.75-auc,0)+max(prev-ap,0)
        rows.append(dict(method=method,feasible=feasible,violation=violation,recall=recall,fpr=fpr,mean_auc=auc,mean_AP=ap,partial_auc=float(np.mean(pa))))
    return pd.DataFrame(rows).sort_values(['feasible','violation','recall','partial_auc','fpr','method'],ascending=[False,True,False,False,True,True])

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'summary.json').exists():raise RuntimeError('No overwrite of disclosed results')
    freeze=json.loads((ROOT/'protocols/profile_v9_freeze.json').read_text())
    assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items())
    names=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text())
    inner=pd.read_csv(BASE/'inner_predictions.csv');roles=pd.read_csv(BASE/'roles.csv')
    pred=[];calibration=[];choices=[];summaries=[]
    for source in ['brand1','brand2','brand3']:
        data=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv')
        for fold in range(5):
            q=inner[(inner.source==source)&(inner.fold==fold)]
            rank=rank_candidates(q);method=rank.iloc[0].method
            choices.extend(dict(source=source,fold=fold,selected=(r.method==method),**r._asdict()) for r in rank.itertuples(index=False))
            rr=roles[(roles.source==source)&(roles.fold==fold)&(roles.inner==-1)]
            groups={role:data[data.car.isin(g.car)] for role,g in rr.groupby('role')}
            fit,cal,test=groups['fit'],groups['calibration'],groups['outer_development']
            assert not(set(q.car)&set(test.car))
            m=models.estimator(method);m.fit(fit[names],fit.label)
            cs=engine.score(m,cal,names);ts=engine.score(m,test,names);threshold=engine.cut(cs)
            calibration.extend(dict(source=source,fold=fold,car=int(c),score=float(s),threshold=threshold) for c,s in zip(cal.car,cs))
            for c,y,s in zip(test.car,test.label,ts):
                p=(1+sum(cs>=s))/(len(cs)+1)
                pred.append(dict(source=source,fold=fold,car=int(c),label=int(y),method=method,raw_score=float(s),score=1-p,normal_tail_p=float(p),threshold=threshold,predicted_anomaly=int(s>threshold),normal_calibration_evs=len(cs)))
            print(json.dumps(dict(source=source,fold=fold,method=method,inner_feasible=bool(rank.iloc[0].feasible))),flush=True)
    p=pd.DataFrame(pred)
    for source,q in p.groupby('source'):
        m=engine.metrics(q.label,q.score,q.predicted_anomaly)
        m.update(source=source,numeric_development_gates_met=bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence']))
        summaries.append(m)
    summary=dict(experiment='v9_operating_point_first',status='DEVELOPMENT_ONLY',full_battery_ev_validation_passed=False,independent_final_test=False,production_enabled=False,final_integration_ready=False,source_evs=347,results=summaries,all_profile_numeric_development_gates_met=all(x['numeric_development_gates_met'] for x in summaries),selection='Cached v8 INNER scores only. Feasible inner FPR<=.1,mean-fold AUC>=.75,mean-fold AP>prevalence; then smallest violation and highest recall,partial AUC,lowest FPR,name. Outer scores never select models or thresholds.',threshold='Unchanged v7/v8 finite-sample normal-only calibration threshold, strict >',scope='All347EVs previously exposed. This objective change is another disclosed development experiment, not a new final test. DTI has no predictions.')
    p.to_csv(OUT/'outer_predictions.csv',index=False)
    pd.DataFrame(calibration).to_csv(OUT/'calibration_scores.csv',index=False)
    pd.DataFrame(choices).to_csv(OUT/'candidate_selection.csv',index=False)
    pd.DataFrame(summaries).to_csv(OUT/'comparison_by_source.csv',index=False)
    assert all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items())
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary),flush=True)

if __name__=='__main__':main()
