"""Threshold development after v4; original v4 outputs remain immutable."""
from pathlib import Path
import json, hashlib, math, time
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.ensemble import HistGradientBoostingClassifier
from develop_v4 import ROOT, SEED, metrics, make_candidates

OUT=ROOT/'reports'/'experiments'/'20261022_ev_fault_v5_calibration_development'

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'summary.json').exists(): raise RuntimeError('Do not overwrite historical outputs')
    protocol=ROOT/'protocols'/'calibration_v5.json'; ph=hashlib.sha256(protocol.read_bytes()).hexdigest()
    d=pd.read_csv(ROOT/'data/processed/brand1_vehicle_features.csv').sort_values('car').reset_index(drop=True)
    cols=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text())
    saved=np.load(ROOT/'data/processed/brand1_snippet_features.npz',allow_pickle=False)
    X,cars,ys=saved['X'],saved['car'],saved['label']
    predictions=[]; calibration=[]; foldrows=[]
    for fold,(di,ti) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(d,d.label)):
        fi,ci=train_test_split(di,test_size=.2,stratify=d.iloc[di].label,random_state=SEED+fold)
        fit,cal,test=d.iloc[fi],d.iloc[ci],d.iloc[ti]
        fitids=set(fit.car); raw={}
        for name in ['extra_trees','random_forest']:
            model,_=make_candidates()[name]; model.fit(fit[cols],fit.label)
            raw[name]=(model.predict_proba(cal[cols])[:,1],model.predict_proba(test[cols])[:,1])
        mask=np.isin(cars,list(fitids)); cc=fit.label.value_counts().to_dict();nc={c:int(np.sum(cars==c)) for c in fitids}
        w=np.array([1/(nc[int(c)]*cc[int(y)]) for c,y in zip(cars[mask],ys[mask])]);w*=len(w)/w.sum()
        model=HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=7,min_samples_leaf=100,l2_regularization=10,max_bins=63,learning_rate=.05,early_stopping=False,random_state=SEED)
        model.fit(X[mask],ys[mask],sample_weight=w)
        ps={}
        for f in [cal,test]:
            ix=np.flatnonzero(np.isin(cars,f.car));p=model.predict_proba(X[ix])[:,1]
            for c in f.car:ps[int(c)]=float(np.quantile(p[cars[ix]==c],.95))
        raw['weak_hgb_q95']=(np.array([ps[int(c)] for c in cal.car]),np.array([ps[int(c)] for c in test.car]))
        for name,(cs,ts) in raw.items():
            calibration.extend(dict(fold=fold,model=name,car=int(c),label=int(y),score=float(s)) for c,y,s in zip(cal.car,cal.label,cs))
            normal=cs[cal.label.to_numpy()==0]
            for quantile in [.8,.85,.9,.95]:
                # Empirical operating-point calibration; no coverage guarantee.
                threshold=float(np.quantile(normal,quantile,method='linear'))
                pred=(ts>=threshold).astype(int);method=f'{name}__normal_q{int(quantile*100)}'
                foldrows.append(dict(fold=fold,method=method,threshold=threshold,**metrics(test.label,ts,pred)))
                predictions.extend(dict(fold=fold,method=method,car=int(c),label=int(y),score=float(s),threshold=threshold,predicted_anomaly=int(p)) for c,y,s,p in zip(test.car,test.label,ts,pred))
        print('v5 fold',fold,'complete',flush=True)
    p=pd.DataFrame(predictions);f=pd.DataFrame(foldrows);rows=[]
    for method,q in p.groupby('method'):
        m=metrics(q.label,q.score,q.predicted_anomaly);sub=f[f.method==method]
        m.update(method=method,mean_fold_auc=float(sub.auc.mean()),mean_fold_partial_auc=float(sub.partial_auc_fpr010.mean()))
        m['numeric_development_gates_met']=bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence'])
        rows.append(m)
    feasible=[r for r in rows if r['fpr']<=.1 and r['auc']>=.75 and r['AP']>r['prevalence']]
    feasible.sort(key=lambda r:(-r['recall'],r['fpr'],-r['mean_fold_partial_auc'],r['method']))
    selected=feasible[0] if feasible else None
    p.to_csv(OUT/'out_of_fold_predictions.csv',index=False);f.to_csv(OUT/'fold_metrics.csv',index=False)
    pd.DataFrame(calibration).to_csv(OUT/'calibration_scores.csv',index=False)
    pd.DataFrame(rows).to_csv(OUT/'candidate_comparison.csv',index=False)
    assert hashlib.sha256(protocol.read_bytes()).hexdigest()==ph
    summary=dict(status='DEVELOPMENT_ONLY',independent_final_test=False,full_battery_ev_validation_passed=False,production_enabled=False,protocol_sha256=ph,selected=selected,results=rows,qualification='These data were exposed before v4 and method/operating-point selection uses development outcomes. Even a numeric development gate match is not an independent PASS. Empirical quantiles do not guarantee future FPR.')
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(dict(status=summary['status'],selected=selected)),flush=True)

if __name__=='__main__': main()
