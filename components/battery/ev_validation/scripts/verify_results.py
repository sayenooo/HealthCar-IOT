"""Independent arithmetic, split, freeze and saved-model verification."""
from pathlib import Path
from decimal import Decimal,localcontext
from datetime import date
import json,hashlib,math
import numpy as np,pandas as pd,joblib
from scipy.stats import rankdata

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/verification'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def independent_metrics(q):
    y=q.label.to_numpy(int);s=q.score.to_numpy(float);p=q.predicted_anomaly.to_numpy(int)
    n0=int(sum(y==0));n1=int(sum(y==1))
    auc=(rankdata(s)[y==1].sum()-n1*(n1+1)/2)/(n1*n0)
    order=np.argsort(-s,kind='stable');yy=y[order];ss=s[order]
    ends=np.r_[np.flatnonzero(np.diff(ss)!=0),len(ss)-1];tp=np.cumsum(yy)[ends];count=ends+1
    ap=float(np.sum(np.diff(np.r_[0,tp/n1])*(tp/count)))
    return dict(auc=float(auc),AP=ap,recall=float(np.sum((p==1)&(y==1))/n1),fpr=float(np.sum((p==1)&(y==0))/n0),TP=int(np.sum((p==1)&(y==1))),FP=int(np.sum((p==1)&(y==0))),TN=int(np.sum((p==0)&(y==0))),FN=int(np.sum((p==0)&(y==1))))
def main():
    OUT.mkdir(parents=True,exist_ok=True);checks=[]
    def check(name,condition):
        checks.append(dict(check=name,passed=bool(condition)))
        if not condition:raise AssertionError(name)
    manifest=json.loads((ROOT/'manifest.json').read_text())
    check('v4 training script and preregistered protocol unchanged',sha(ROOT/'scripts/develop_v4.py')==manifest['script_sha256'] and sha(ROOT/'protocols/development_v4.json')==manifest['protocol_sha256'])
    check('all original development input hashes unchanged',all(sha(ROOT/'data/processed'/name)==digest for name,digest in manifest['input_sha256'].items()))
    for proto,freeze,script in [('calibration_v5.json','calibration_v5_freeze.json','calibrate_v5.py'),('external_transfer.json','external_transfer_freeze.json','evaluate_external.py')]:
        f=json.loads((ROOT/'protocols'/freeze).read_text());check('frozen code and protocol '+proto,sha(ROOT/'scripts'/script)==f['script_sha256'] and sha(ROOT/'protocols'/proto)==f['protocol_sha256'])
    f=json.loads((ROOT/'protocols/profile_v6_freeze.json').read_text());check('v6 code and protocol unchanged',all(sha(ROOT/name)==digest for name,digest in f.items()))
    for version,filename in [('v4','v4_development_roles.csv'),('v6','v6_profile_development_roles.csv')]:
        roles=pd.read_csv(ROOT/'data/splits'/filename)
        okay=True
        for _,g in roles.groupby('fold'):
            sets=[set(x.car) for _,x in g.groupby('role')]
            okay &= len(sets)==3 and all(not sets[i]&sets[j] for i in range(3) for j in range(i))
        check(version+' whole-vehicle fit/calibration/development roles disjoint',okay)
    runs=[('20261022_ev_fault_v4_development','results'),('20261022_ev_fault_v5_calibration_development','results')]
    for run,_ in runs:
        folder=ROOT/'reports/experiments'/run;s=json.loads((folder/'summary.json').read_text());p=pd.read_csv(folder/'out_of_fold_predictions.csv')
        okay=True
        for m in s['results']:
            q=p[p.method==m['method']];v=independent_metrics(q)
            okay &= len(q)==198 and q.car.nunique()==198 and all(abs(v[k]-m[k])<1e-12 for k in v)
        check(run+' independent rank-AUC/AP and confusion arithmetic',okay)
        check(run+' remains development-only with release disabled',not s['full_battery_ev_validation_passed'] and not s['production_enabled'] and not s['independent_final_test'])
    folder=ROOT/'reports/experiments/20261022_brand3_external_transfer';s=json.loads((folder/'summary.json').read_text());p=pd.read_csv(folder/'test_predictions.csv');v=independent_metrics(p)
    check('external test independent rank-AUC/AP and confusion arithmetic',all(abs(v[k]-s['test_metrics'][k])<1e-12 for k in v))
    check('external FAIL preserved; no release or integration',s['source_benchmark_numeric_decision']=='FAIL' and not s['full_battery_ev_validation_passed'] and not s['production_enabled'] and not s['final_integration_ready'])
    roles=pd.read_csv(ROOT/'data/splits/brand3_external_roles.csv');calids=set(roles[roles.role=='calibration'].car);testids=set(roles[roles.role=='external_test'].car)
    check('external source calibration and test disjoint and exhaustive',not calids&testids and len(calids|testids)==100 and set(p.car)==testids)
    modeldir=ROOT/'models/20261022_brand3_external_transfer';locked=json.loads((modeldir/'selection_locked_before_test.json').read_text());model=joblib.load(modeldir/'model.joblib')
    check('saved model equals pre-test model hash',sha(modeldir/'model.joblib')==locked['model_sha256'])
    names=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text());df=pd.read_csv(ROOT/'data/processed/brand3_vehicle_features.csv').set_index('car')
    check('model predictors exclude IDs labels timestamps mileage and counts',all(n not in names for n in ['car','label','timestamp','mileage','snippets_available','snippets_sampled','source']))
    x=df.loc[p.car,names];batch=model.predict_proba(x)[:,1]
    single=np.array([model.predict_proba(x.iloc[[i]])[0,1] for i in range(len(x))])
    check('all65saved external model scores match batch and single-object replay',np.allclose(batch,p.score,rtol=0,atol=1e-12) and np.allclose(batch,single,rtol=0,atol=1e-12))
    cal=pd.read_csv(folder/'calibration_scores.csv');cut=float(np.quantile(cal.loc[cal.label==0,'score'],.9,method='linear'))
    check('external threshold uses only32normal calibration EVs',sum(cal.label==0)==32 and abs(cut-locked['threshold'])<1e-12 and abs(cut-s['threshold'])<1e-12)
    check('external predictions use frozen threshold unchanged',np.array_equal((p.score>=cut).astype(int),p.predicted_anomaly))
    run=ROOT/'reports/experiments/20261022_ev_fault_v6_profile_development';s6=json.loads((run/'summary.json').read_text());p6=pd.read_csv(run/'out_of_fold_predictions.csv')
    okay=True
    for m in s6['results']:
        q=p6[p6.method==m['method']]
        if m['source']!='ALL':q=q[q.source==m['source']]
        v=independent_metrics(q);okay &= all(abs(v[k]-m[k])<1e-12 for k in v)
    check('v6 all source-specific and pooled metrics independently reproduced',okay)
    check('v6 source-specific failures retained despite pooled gate match',any(m['source']=='brand2' and m['method']=='separate_profile_models' and not m['numeric_development_gates_met'] for m in s6['results']) and not s6['full_battery_ev_validation_passed'])
    # Historical capacity result is reproduced; this is not a fresh validation.
    cap=ROOT/'reference/capacity';raw=pd.read_csv(cap/'final_capacity_measurements.csv');fore=pd.read_csv(cap/'historical_forecasts.csv');frozen=json.loads((cap/'frozen_model.json').read_text());orig=json.loads((cap/'historical_summary.json').read_text())
    okay=True
    for r in fore.itertuples():
        g=raw[raw.vin==r.vin].sort_values('test_date');a,b=g.iloc[-3],g.iloc[-2];gap=(date.fromisoformat(b.test_date)-date.fromisoformat(a.test_date)).days
        with localcontext() as ctx:
            ctx.prec=40
            point=Decimal(str(b.capacity_ah))+Decimal('.5')*(Decimal(str(b.capacity_ah))-Decimal(str(a.capacity_ah)))*Decimal(r.horizon_days)/Decimal(gap)
            rad=Decimal(str(frozen['q']))*(Decimal(r.horizon_days)/Decimal(365)).sqrt()*Decimal(str(r.rated_capacity_ah))/Decimal(100)
            okay &= abs(float(point)-r.prediction_ah)<1e-10 and abs(float(point-rad)-r.lower_ah)<1e-10 and abs(float(point+rad)-r.upper_ah)<1e-10
    check('historical four-EV capacity points and intervals independently reproduced with Decimal',okay)
    mae=float(np.mean(abs(fore.prediction_ah-fore.observed_ah)));base=float(np.mean(abs(fore.persistence_ah-fore.observed_ah)))
    check('historical capacity MAE and baseline independently reproduced',abs(mae-orig['mae_ah'])<1e-12 and abs(base-orig['persistence_mae_ah'])<1e-12)
    pd.DataFrame(checks).to_csv(OUT/'checks.csv',index=False)
    (OUT/'summary.json').write_text(json.dumps(dict(checks=len(checks),all_passed=all(c['passed'] for c in checks),scope='Arithmetic, source-role isolation, immutable freezes, saved-model replay and reproduction of prior capacity evidence; not EV deployment validity.'),indent=2))
    print(json.dumps(dict(checks=len(checks),all_passed=True)),flush=True)

if __name__=='__main__':main()
