"""Known-source profile development after transfer FAIL. No fresh test claim."""
from pathlib import Path
import hashlib,json
import numpy as np,pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import StratifiedKFold,train_test_split
from sklearn.metrics import roc_auc_score
from develop_v4 import ROOT,SEED,metrics

OUT=ROOT/'reports/experiments/20261022_ev_fault_v6_profile_development'
def estimator():return ExtraTreesClassifier(n_estimators=300,min_samples_leaf=2,max_features=.5,class_weight='balanced',n_jobs=1,random_state=SEED)
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'summary.json').exists():raise RuntimeError('No overwrite of historical experiments')
    proto=ROOT/'protocols/profile_v6.json';ph=hashlib.sha256(proto.read_bytes()).hexdigest()
    names=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text())
    ds=[]
    for source in ['brand1','brand2','brand3']:
        d=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv');d['source']=source;ds.append(d)
    d=pd.concat(ds,ignore_index=True).sort_values(['source','car']).reset_index(drop=True)
    assert len(d)==347 and d.car.nunique()==347
    strata=d.source+'_'+d.label.astype(str);rows=[];roles=[]
    for fold,(di,ti) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(d,strata)):
        fi,ci=train_test_split(di,test_size=.2,stratify=strata.iloc[di],random_state=SEED+fold)
        fit,cal,test=d.iloc[fi],d.iloc[ci],d.iloc[ti]
        assert not(set(fit.car)&set(cal.car) or set(fit.car)&set(test.car) or set(cal.car)&set(test.car))
        roles.extend(dict(fold=fold,source=r.source,car=int(r.car),role=role) for role,f in [('fit',fit),('calibration',cal),('outer_development',test)] for r in f.itertuples())
        # Context reference is learned exclusively from normal FIT vehicles.
        global_iqr=fit[names].quantile(.75)-fit[names].quantile(.25)
        def normalize(frame):
            a=frame[names].to_numpy().copy()
            for source in frame.source.unique():
                normal=fit[(fit.source==source)&(fit.label==0)][names]
                center=normal.median().to_numpy();iqr=(normal.quantile(.75)-normal.quantile(.25)).to_numpy()
                scale=np.maximum(np.maximum(iqr,.1*global_iqr.to_numpy()),1e-6)
                mask=frame.source.to_numpy()==source;a[mask]=np.clip((a[mask]-center)/scale,-100,100)
            return a
        fitx,calx,testx=normalize(fit),normalize(cal),normalize(test)
        rawmodel=estimator();rawmodel.fit(fit[names],fit.label)
        normmodel=estimator();normmodel.fit(fitx,fit.label)
        candidates={'pooled_raw':(rawmodel.predict_proba(cal[names])[:,1],rawmodel.predict_proba(test[names])[:,1]),'pooled_profile_normalized':(normmodel.predict_proba(calx)[:,1],normmodel.predict_proba(testx)[:,1])}
        cscore=np.zeros(len(cal));tscore=np.zeros(len(test))
        for source in d.source.unique():
            f=fit[fit.source==source];m=estimator();m.fit(f[names],f.label)
            cm=cal.source.to_numpy()==source;tm=test.source.to_numpy()==source
            cscore[cm]=m.predict_proba(cal.loc[cm,names])[:,1];tscore[tm]=m.predict_proba(test.loc[tm,names])[:,1]
        candidates['separate_profile_models']=(cscore,tscore)
        for method,(cs,ts) in candidates.items():
            # Thresholds are source-specific; small calibration samples are reported.
            for source in d.source.unique():
                cm=(cal.source.to_numpy()==source)&(cal.label.to_numpy()==0);tm=test.source.to_numpy()==source
                threshold=float(np.quantile(cs[cm],.9,method='linear'))
                for c,y,s in zip(test.loc[tm,'car'],test.loc[tm,'label'],ts[tm]):rows.append(dict(fold=fold,method=method,source=source,car=int(c),label=int(y),score=float(s),threshold=threshold,predicted_anomaly=int(s>=threshold),normal_calibration_evs=int(cm.sum())))
        print('v6 fold',fold,'complete',flush=True)
    pred=pd.DataFrame(rows);summary=[]
    for method,q in pred.groupby('method'):
        for source,qq in [('ALL',q)]+list(q.groupby('source')):
            m=metrics(qq.label,qq.score,qq.predicted_anomaly);m.update(method=method,source=source)
            m['numeric_development_gates_met']=bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence'])
            summary.append(m)
    # Post-test domain-shift diagnostic; these scores never select a threshold.
    two=d[d.source.isin(['brand1','brand3'])];target=(two.source=='brand3').astype(int).to_numpy();scores=np.zeros(len(two))
    for fi,ti in StratifiedKFold(5,shuffle=True,random_state=SEED).split(two,target):
        m=estimator();m.fit(two.iloc[fi][names],target[fi]);scores[ti]=m.predict_proba(two.iloc[ti][names])[:,1]
    pd.DataFrame(dict(car=two.car,source=two.source,domain_label=target,domain_score=scores)).to_csv(OUT/'domain_shift_predictions.csv',index=False)
    result=dict(status='DEVELOPMENT_ONLY_AFTER_EXTERNAL_FAIL',independent_final_test=False,full_battery_ev_validation_passed=False,production_enabled=False,source_evs={s:int(sum(d.source==s)) for s in d.source.unique()},posthoc_domain_classifier_auc=float(roc_auc_score(target,scores)),results=summary,protocol_sha256=ph,qualification='All347EVs are now disclosed development data. Source references use only fit normals. Source calibration groups are small, especially brand2. High domain-classifier AUC indicates separable source distributions, not a proven causal explanation of failure. Source-specific models cannot be enabled for unknown sources.')
    assert hashlib.sha256(proto.read_bytes()).hexdigest()==ph
    pred.to_csv(OUT/'out_of_fold_predictions.csv',index=False);pd.DataFrame(summary).to_csv(OUT/'comparison_by_source.csv',index=False);pd.DataFrame(roles).to_csv(ROOT/'data/splits/v6_profile_development_roles.csv',index=False)
    (OUT/'summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

if __name__=='__main__':main()
