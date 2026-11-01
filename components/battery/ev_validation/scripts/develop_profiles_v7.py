"""Nested known-profile DEVELOPMENT; all source vehicles were exposed previously."""
from pathlib import Path
import hashlib, json, math, platform
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, average_precision_score, confusion_matrix
from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/experiments/20261027_profile_v7_nested'
SEED = 20261027

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def candidates():
    return ['et_leaf1', 'et_leaf2', 'et_leaf4', 'rf_leaf3', 'logistic_all', 'logistic_spreads', 'svm_rbf']

def estimator(name):
    if name.startswith('et_'):
        return ExtraTreesClassifier(n_estimators=300, min_samples_leaf=int(name[-1]), max_features=.5, class_weight='balanced', n_jobs=1, random_state=SEED)
    if name == 'rf_leaf3':
        return RandomForestClassifier(n_estimators=300, min_samples_leaf=3, max_features=.5, class_weight='balanced', n_jobs=1, random_state=SEED)
    if name.startswith('logistic'):
        return make_pipeline(StandardScaler(), LogisticRegression(C=.1, class_weight='balanced', max_iter=5000, random_state=SEED))
    return make_pipeline(StandardScaler(), SVC(C=1, class_weight='balanced', gamma='scale'))

def columns(name, names):
    return [x for x in names if 'cell_voltage_spread' in x or 'temperature_spread' in x] if name == 'logistic_spreads' else names

def score(model, frame, cols):
    if hasattr(model, 'predict_proba'):
        return model.predict_proba(frame[cols])[:, 1]
    return model.decision_function(frame[cols])

def roles(pool, seed):
    normals = pool.loc[pool.label == 0, 'car'].to_numpy().copy()
    np.random.default_rng(seed).shuffle(normals)
    n = max(9, math.ceil(.35 * len(normals)))
    if len(normals) - n < 4:
        raise ValueError('Insufficient normal fit/calibration EVs')
    cal = pool[pool.car.isin(normals[:n])].copy()
    fit = pool[~pool.car.isin(normals[:n])].copy()
    assert fit.label.nunique() == 2 and (cal.label == 0).all()
    return fit, cal

def cut(cal_scores):
    a = np.sort(np.asarray(cal_scores))
    rank = math.ceil((len(a) + 1) * .9)
    return float(a[rank-1]) if rank <= len(a) else float('inf')

def ci(k, n):
    return [float(beta.ppf(.025,k,n-k+1)) if k else 0., float(beta.ppf(.975,k+1,n-k)) if k < n else 1.]

def metrics(y, s, p):
    tn,fp,fn,tp = map(int, confusion_matrix(y,p,labels=[0,1]).ravel())
    return dict(evs=len(y), TN=tn, FP=fp, FN=fn, TP=tp, auc=float(roc_auc_score(y,s)), AP=float(average_precision_score(y,s)), partial_auc_fpr010=float(roc_auc_score(y,s,max_fpr=.1)), recall=tp/(tp+fn), fpr=fp/(fp+tn), prevalence=float(np.mean(y)), recall_ci95=ci(tp,tp+fn), fpr_ci95=ci(fp,fp+tn))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'summary.json').exists():
        raise RuntimeError('Refusing to overwrite an experiment')
    frozen=json.loads((ROOT/'protocols/profile_v7_freeze.json').read_text())
    assert all(sha(ROOT/p)==h for p,h in frozen['hashes'].items())
    names=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text())
    assert not set(names) & {'car','label','source','timestamp','mileage','snippets_available','snippets_sampled'}
    oldroles=pd.read_csv(ROOT/'data/splits/v6_profile_development_roles.csv')
    rows=[]; innerrows=[]; chosen=[]; role_rows=[]; calibration=[]
    for source in ['brand1','brand2','brand3']:
        data=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').sort_values('car').reset_index(drop=True)
        assert np.isfinite(data[names].to_numpy()).all() and data.car.nunique()==len(data)
        for fold in range(5):
            ids=set(oldroles.loc[(oldroles.source==source)&(oldroles.fold==fold)&(oldroles.role=='outer_development'),'car'])
            test=data[data.car.isin(ids)].copy(); pool=data[~data.car.isin(ids)].copy()
            evaluations=[]
            for inner,(a,b) in enumerate(StratifiedKFold(3,shuffle=True,random_state=SEED+fold).split(pool,pool.label)):
                fit,cal=roles(pool.iloc[a],SEED+100*fold+inner)
                val=pool.iloc[b]
                assert not(set(fit.car)&set(cal.car) or set(fit.car)&set(val.car) or set(cal.car)&set(val.car))
                for role,frame in [('fit',fit),('calibration',cal),('inner_validation',val)]:
                    role_rows.extend(dict(source=source,fold=fold,inner=inner,role=role,car=int(c)) for c in frame.car)
                for name in candidates():
                    cols=columns(name,names); model=estimator(name); model.fit(fit[cols],fit.label)
                    cs=score(model,cal,cols); vs=score(model,val,cols); threshold=cut(cs)
                    m=metrics(val.label,vs,vs>threshold)
                    evaluations.append(dict(method=name,inner=inner,**m))
                    innerrows.extend(dict(source=source,fold=fold,inner=inner,method=name,car=int(c),label=int(y),score=float(s),threshold=threshold,predicted_anomaly=int(s>threshold)) for c,y,s in zip(val.car,val.label,vs))
            # Model selection never sees outer-development labels or calibration scores.
            ranked=pd.DataFrame(evaluations).groupby('method',as_index=False).agg(partial_auc=('partial_auc_fpr010','mean'),recall=('recall','mean'),fpr=('fpr','mean'))
            ranked=ranked.sort_values(['partial_auc','recall','fpr','method'],ascending=[False,False,True,True])
            name=ranked.iloc[0].method; chosen.extend(dict(source=source,fold=fold,selected=(r.method==name),**r._asdict()) for r in ranked.itertuples(index=False))
            fit,cal=roles(pool,SEED+1000+fold)
            assert not(set(fit.car)&set(cal.car) or set(fit.car)&set(test.car) or set(cal.car)&set(test.car))
            for role,frame in [('fit',fit),('calibration',cal),('outer_development',test)]:
                role_rows.extend(dict(source=source,fold=fold,inner=-1,role=role,car=int(c)) for c in frame.car)
            cols=columns(name,names); model=estimator(name); model.fit(fit[cols],fit.label)
            cs=score(model,cal,cols); ts=score(model,test,cols); threshold=cut(cs)
            calibration.extend(dict(source=source,fold=fold,car=int(c),score=float(s),threshold=threshold) for c,s in zip(cal.car,cs))
            # Normal-calibration empirical tail ranks make fold-specific score scales comparable.
            # Small groups make ranks coarse. No pooled probability interpretation is permitted.
            for c,y,s in zip(test.car,test.label,ts):
                p=(1+int(np.sum(cs>=s)))/(len(cs)+1)
                rows.append(dict(source=source,fold=fold,car=int(c),label=int(y),method=name,raw_score=float(s),score=1-p,normal_tail_p=p,threshold=threshold,predicted_anomaly=int(s>threshold),normal_calibration_evs=len(cs)))
            pd.DataFrame(rows).to_csv(OUT/'outer_predictions.csv',index=False)
            print(json.dumps(dict(source=source,fold=fold,selected=name,normal_calibration_evs=len(cs))),flush=True)
    pred=pd.DataFrame(rows); result=[]
    for source,q in pred.groupby('source'):
        assert q.car.nunique()==len(q)
        m=metrics(q.label,q.score,q.predicted_anomaly)
        m.update(source=source,numeric_development_gates_met=bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence']))
        result.append(m)
    # Pooled metrics are descriptive; acceptance always requires each profile separately.
    pooled=metrics(pred.label,pred.score,pred.predicted_anomaly)
    summary=dict(status='NESTED_DEVELOPMENT_ONLY',full_battery_ev_validation_passed=False,independent_final_test=False,production_enabled=False,final_integration_ready=False,source_evs=347,results=result,pooled_descriptive=pooled,all_profile_numeric_development_gates_met=all(r['numeric_development_gates_met'] for r in result),selection='Inner 3-fold mean standardized partial AUC at FPR .1, then recall/fpr/name; no outer selection',threshold='Normal-only calibration finite-sample 90th order statistic, strict >; minimum 9 normal calibration vehicles',scope='All 347 vehicles were exposed before this experiment. Neither nested splits nor conformal calibration create fresh independent evidence. Exchangeability across future fleets is unproven.',versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__))
    pd.DataFrame(innerrows).to_csv(OUT/'inner_predictions.csv',index=False)
    pd.DataFrame(chosen).to_csv(OUT/'inner_candidate_comparison.csv',index=False)
    pd.DataFrame(role_rows).to_csv(OUT/'roles.csv',index=False)
    pd.DataFrame(calibration).to_csv(OUT/'calibration_scores.csv',index=False)
    pd.DataFrame(result).to_csv(OUT/'comparison_by_source.csv',index=False)
    assert all(sha(ROOT/p)==h for p,h in frozen['hashes'].items())
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary),flush=True)

if __name__=='__main__':
    main()
