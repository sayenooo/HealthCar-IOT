"""Independent arithmetic, role isolation, calibration and frozen-input checks."""
from pathlib import Path
import hashlib,json,math
import numpy as np
import pandas as pd
from scipy.stats import rankdata

ROOT=Path(__file__).resolve().parents[1]

def arithmetic(q):
    y=q.label.to_numpy(int);s=q.score.to_numpy(float);p=q.predicted_anomaly.to_numpy(int)
    n1=sum(y==1);n0=sum(y==0)
    auc=(rankdata(s)[y==1].sum()-n1*(n1+1)/2)/(n0*n1)
    order=np.argsort(-s,kind='stable');yy=y[order];ss=s[order]
    ends=np.r_[np.flatnonzero(np.diff(ss)!=0),len(ss)-1];tp=np.cumsum(yy)[ends]
    ap=np.sum(np.diff(np.r_[0,tp/n1])*(tp/(ends+1)))
    return dict(auc=float(auc),AP=float(ap),TP=int(sum((y==1)&(p==1))),FP=int(sum((y==0)&(p==1))),TN=int(sum((y==0)&(p==0))),FN=int(sum((y==1)&(p==0))),recall=float(np.mean(p[y==1])),fpr=float(np.mean(p[y==0])))

def main():
    checks=[]
    def check(name,value):
        checks.append(dict(check=name,passed=bool(value)))
        if not value:raise AssertionError(name)
    for v in [7,8,9]:
        freeze=json.loads((ROOT/f'protocols/profile_v{v}_freeze.json').read_text())
        check(f'v{v} frozen code/data/protocol/roles unchanged',all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items()))
    base=ROOT/'reports/experiments/20261029_profile_v8_regularized'
    roles=pd.read_csv(base/'roles.csv');inner=pd.read_csv(base/'inner_predictions.csv')
    old=pd.read_csv(ROOT/'reports/experiments/20261027_profile_v7_nested/outer_predictions.csv')
    for version,folder in [(8,base),(9,ROOT/'reports/experiments/20261029_profile_v9_operating_point')]:
        pred=pd.read_csv(folder/'outer_predictions.csv');cal=pd.read_csv(folder/'calibration_scores.csv');summary=json.loads((folder/'summary.json').read_text())
        check(f'v{version} exactly347 unique EV predictions',len(pred)==347 and not pred.duplicated(['source','car']).any())
        check(f'v{version} same outer assignments as v7',pred[['source','fold','car']].sort_values(['source','car']).reset_index(drop=True).equals(old[['source','fold','car']].sort_values(['source','car']).reset_index(drop=True)))
        isolated=thresholds=True
        for (source,fold),q in pred.groupby(['source','fold']):
            outer=set(q.car);rr=roles[(roles.source==source)&(roles.fold==fold)]
            for i,g in rr.groupby('inner'):
                groups=[set(x.car) for _,x in g.groupby('role')]
                isolated &= len(groups)==3 and all(not a&b for j,a in enumerate(groups) for b in groups[:j])
                if i>=0:isolated &= not outer&set(g.car)
            ii=inner[(inner.source==source)&(inner.fold==fold)];isolated &= not outer&set(ii.car)
            c=cal[(cal.source==source)&(cal.fold==fold)];df=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').set_index('car')
            thresholds &= len(c)>=9 and (df.loc[c.car,'label']==0).all() and not set(c.car)&outer
            sorted_c=sorted(c.score);expected=sorted_c[math.ceil(.9*(len(sorted_c)+1))-1]
            thresholds &= np.allclose(q.threshold,expected,atol=1e-12,rtol=0) and np.array_equal((q.raw_score>expected).astype(int),q.predicted_anomaly)
            for r in q.itertuples():
                p=(1+sum(c.score>=r.raw_score))/(len(c)+1)
                thresholds &= abs(r.score-(1-p))<1e-12
        check(f'v{version} nested role disjointness and outer exclusion',isolated)
        check(f'v{version} normal-only thresholds/ranks/decisions reproduced',thresholds)
        numerical=True;gate_flags=True
        for result in summary['results']:
            q=pred[pred.source==result['source']];m=arithmetic(q)
            numerical &= all(abs(m[k]-result[k])<1e-12 for k in m)
            eligible=m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>q.label.mean()
            gate_flags &= bool(eligible)==result['numeric_development_gates_met']
        check(f'v{version} independent AUC/AP/confusion arithmetic',numerical)
        check(f'v{version} profile gate flags derive from original gates',gate_flags)
        check(f'v{version} no independent PASS production or integration',all(summary[x] is False for x in ['full_battery_ev_validation_passed','independent_final_test','production_enabled','final_integration_ready']))
    # v9 picks exclusively from the cached inner experiment, not outer scores.
    from sklearn.metrics import roc_auc_score,average_precision_score
    v9=ROOT/'reports/experiments/20261029_profile_v9_operating_point';pred=pd.read_csv(v9/'outer_predictions.csv');selection=True
    for (source,fold),outer in pred.groupby(['source','fold']):
        records=[]
        for method,g in inner[(inner.source==source)&(inner.fold==fold)].groupby('method'):
            auc=[];ap=[];partial=[]
            for _,q in g.groupby('inner'):
                auc.append(roc_auc_score(q.label,q.score));ap.append(average_precision_score(q.label,q.score));partial.append(roc_auc_score(q.label,q.score,max_fpr=.1))
            m=arithmetic(g);a=float(np.mean(auc));ap=float(np.mean(ap));prev=g.label.mean()
            feasible=m['fpr']<=.1 and a>=.75 and ap>prev
            violation=max(m['fpr']-.1,0)+max(.75-a,0)+max(prev-ap,0)
            key=(not feasible,violation,-m['recall'],-np.mean(partial),m['fpr'],method)
            records.append((key,method))
        selection &= set(outer.method)=={min(records)[1]}
    check('v9 candidate choice independently reconstructed from inner scores',selection)
    out=ROOT/'reports/verification_oct29';out.mkdir(exist_ok=True)
    (out/'summary.json').write_text(json.dumps(dict(all_passed=True,checks=checks,scope='Numerical correctness and role isolation; not real-EV anomaly acceptance'),indent=2))
    print(json.dumps(dict(checks=len(checks),all_passed=True)))

if __name__=='__main__':main()
