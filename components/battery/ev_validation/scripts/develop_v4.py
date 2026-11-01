"""Whole-vehicle DEVELOPMENT comparison; never an independent validation PASS."""
from pathlib import Path
import hashlib, json, math, os, time, platform
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, HistGradientBoostingClassifier, IsolationForest
from sklearn.metrics import roc_auc_score, average_precision_score, confusion_matrix
from scipy.stats import beta

ROOT=Path(__file__).resolve().parents[1]
SEED=20261022
RUN='20261022_ev_fault_v4_development'
OUT=ROOT/'reports'/'experiments'/RUN

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cut(scores):
    a=np.sort(np.asarray(scores)); rank=math.ceil((len(a)+1)*.9)
    return float(np.nextafter(a[rank-1],np.inf)) if rank<=len(a) else float('inf')
def interval(k,n):
    return [float(beta.ppf(.025,k,n-k+1)) if k else 0.,float(beta.ppf(.975,k+1,n-k)) if k<n else 1.]
def metrics(y,s,p):
    tn,fp,fn,tp=map(int,confusion_matrix(y,p,labels=[0,1]).ravel())
    return dict(evs=len(y),TN=tn,FP=fp,FN=fn,TP=tp,auc=float(roc_auc_score(y,s)),AP=float(average_precision_score(y,s)),partial_auc_fpr010=float(roc_auc_score(y,s,max_fpr=.1)),recall=tp/(tp+fn),fpr=fp/(fp+tn),recall_ci95=interval(tp,tp+fn),fpr_ci95=interval(fp,fp+tn),prevalence=float(np.mean(y)))
def make_candidates():
    out={}
    for c in [.01,.1,1.]:
        out[f'logistic_all_C{c:g}']=(make_pipeline(StandardScaler(),LogisticRegression(C=c,class_weight='balanced',max_iter=5000,tol=1e-6,random_state=SEED)),'all')
    for c in [.1,1.]:
        out[f'logistic_spreads_C{c:g}']=(make_pipeline(StandardScaler(),LogisticRegression(C=c,class_weight='balanced',max_iter=5000,tol=1e-6,random_state=SEED)),'spreads')
    out['svm_rbf_C1']=(make_pipeline(StandardScaler(),SVC(C=1,class_weight='balanced',gamma='scale')),'all')
    out['extra_trees']=(ExtraTreesClassifier(n_estimators=300,min_samples_leaf=2,max_features=.5,class_weight='balanced',n_jobs=1,random_state=SEED),'all')
    out['random_forest']=(RandomForestClassifier(n_estimators=300,min_samples_leaf=3,max_features=.5,class_weight='balanced',n_jobs=1,random_state=SEED),'all')
    out['vehicle_hgb']=(HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=7,min_samples_leaf=10,l2_regularization=10,learning_rate=.05,early_stopping=False,random_state=SEED),'all')
    out['healthy_isolation_forest']=(make_pipeline(StandardScaler(),IsolationForest(n_estimators=300,max_samples='auto',n_jobs=1,random_state=SEED)),'all')
    return out

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'summary.json').exists(): raise RuntimeError('Historical outputs must not be overwritten')
    protocol=ROOT/'protocols'/'development_v4.json'; ph=sha(protocol)
    df=pd.read_csv(ROOT/'data'/'processed'/'brand1_vehicle_features.csv').sort_values('car').reset_index(drop=True)
    names=json.loads((ROOT/'data'/'processed'/'vehicle_feature_names.json').read_text())
    spread=[n for n in names if 'cell_voltage_spread' in n or 'temperature_spread' in n]
    data=np.load(ROOT/'data'/'processed'/'brand1_snippet_features.npz',allow_pickle=False)
    Xs,cars,ys=data['X'],data['car'],data['label']
    assert np.isfinite(Xs).all() and np.isfinite(df[names].to_numpy()).all()
    assert len(df)==198 and len(Xs)==47343 and set(cars)==set(df.car)
    assert all(int(df.set_index('car').loc[int(c),'label'])==int(y) for c,y in set(zip(cars,ys)))
    rows=[]; folds=[]; roles=[]
    for fold,(dev_ix,test_ix) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(df,df.label)):
        fit_ix,cal_ix=train_test_split(dev_ix,test_size=.2,stratify=df.iloc[dev_ix].label,random_state=SEED+fold)
        fit,cal,test=df.iloc[fit_ix],df.iloc[cal_ix],df.iloc[test_ix]
        sets={r:set(map(int,f.car)) for r,f in [('fit',fit),('calibration',cal),('outer_development',test)]}
        assert not (sets['fit']&sets['calibration'] or sets['fit']&sets['outer_development'] or sets['calibration']&sets['outer_development'])
        roles.extend(dict(fold=fold,car=c,role=r) for r,ids in sets.items() for c in sorted(ids))
        def add(method,cal_score,score):
            threshold=cut(np.asarray(cal_score)[cal.label.to_numpy()==0]); pred=(np.asarray(score)>=threshold).astype(int)
            folds.append(dict(fold=fold,method=method,threshold=threshold,fit_evs=len(fit),calibration_evs=len(cal),**metrics(test.label,score,pred)))
            rows.extend(dict(fold=fold,method=method,car=int(c),label=int(y),score=float(s),threshold=threshold,predicted_anomaly=int(p)) for c,y,s,p in zip(test.car,test.label,score,pred))
        start=time.monotonic()
        for name,(model,group) in make_candidates().items():
            cols=names if group=='all' else spread
            train=fit[fit.label==0] if name=='healthy_isolation_forest' else fit
            kwargs={}
            if name=='vehicle_hgb':
                counts=train.label.value_counts().to_dict(); kwargs['sample_weight']=np.array([len(train)/(2*counts[int(y)]) for y in train.label])
            model.fit(train[cols],train.label,**kwargs)
            if name=='healthy_isolation_forest': cscore=-model.score_samples(cal[cols]); tscore=-model.score_samples(test[cols])
            elif name.startswith('svm'): cscore=model.decision_function(cal[cols]); tscore=model.decision_function(test[cols])
            else: cscore=model.predict_proba(cal[cols])[:,1]; tscore=model.predict_proba(test[cols])[:,1]
            add(name,cscore,tscore)
        add('cell_spread_baseline',cal['q90__cell_voltage_spread__mean'].to_numpy(),test['q90__cell_voltage_spread__mean'].to_numpy())
        mask=np.isin(cars,list(sets['fit'])); counts=fit.label.value_counts().to_dict()
        car_counts={c:int(np.sum(cars==c)) for c in sets['fit']}
        w=np.array([1/(car_counts[int(c)]*counts[int(y)]) for c,y in zip(cars[mask],ys[mask])]); w*=len(w)/w.sum()
        model=HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=7,min_samples_leaf=100,l2_regularization=10,max_bins=63,learning_rate=.05,early_stopping=False,random_state=SEED)
        model.fit(Xs[mask],ys[mask],sample_weight=w)
        pred={}
        for role in ['calibration','outer_development']:
            ix=np.flatnonzero(np.isin(cars,list(sets[role]))); p=model.predict_proba(Xs[ix])[:,1]
            for c in sets[role]:pred[c]=p[cars[ix]==c]
        for q in [.5,.9,.95,.99]:
            add(f'weak_hgb_q{int(q*100)}',np.array([np.quantile(pred[int(c)],q) for c in cal.car]),np.array([np.quantile(pred[int(c)],q) for c in test.car]))
        pd.DataFrame(rows).to_csv(OUT/'out_of_fold_predictions.csv',index=False)
        pd.DataFrame(folds).to_csv(OUT/'fold_metrics.csv',index=False)
        print(json.dumps(dict(fold=fold,seconds=round(time.monotonic()-start,2),methods=len(folds)//(fold+1))),flush=True)
    pd.DataFrame(roles).to_csv(ROOT/'data'/'splits'/'v4_development_roles.csv',index=False)
    fm=pd.DataFrame(folds); rr=pd.DataFrame(rows); results=[]
    for method,q in rr.groupby('method',sort=False):
        assert len(q)==198 and q.car.nunique()==198
        m=metrics(q.label,q.score,q.predicted_anomaly); f=fm[fm.method==method]
        m.update(method=method,mean_fold_auc=float(f.auc.mean()),mean_fold_partial_auc=float(f.partial_auc_fpr010.mean()),mean_fold_recall=float(f.recall.mean()))
        m['development_numeric_gates_met']=bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence'])
        results.append(m)
    results.sort(key=lambda r:(-r['mean_fold_partial_auc'],-r['mean_fold_recall'],r['method']))
    pd.DataFrame(results).to_csv(OUT/'candidate_comparison.csv',index=False)
    summary=dict(status='DEVELOPMENT_ONLY',independent_final_test=False,full_battery_ev_validation_passed=False,production_enabled=False,protocol_sha256=ph,source_evs=198,source_snippets=len(Xs),candidate_count=len(results),selected_by_development_partial_auc=results[0]['method'],results=results,qualification='All 198 EVs were exposed previously. Candidate selection uses these development comparisons; no new validation PASS is permitted. Pooled AUC is descriptive because scores originate from fold-specific models.',versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__))
    assert sha(protocol)==ph
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(dict(status=summary['status'],top=results[:3])),flush=True)

if __name__=='__main__': main()
