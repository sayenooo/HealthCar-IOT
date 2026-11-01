"""Verify numerical results and whole-vehicle isolation, separately from training."""
from pathlib import Path
import hashlib,json,math
import numpy as np
import pandas as pd
from scipy.stats import rankdata

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'reports/experiments/20261027_profile_v7_nested'

def main():
    checks=[]
    def check(name,value):
        checks.append(dict(check=name,passed=bool(value)))
        if not value:raise AssertionError(name)
    freeze=json.loads((ROOT/'protocols/profile_v7_freeze.json').read_text())
    check('Frozen script protocol and all input hashes unchanged',all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items()))
    pred=pd.read_csv(RUN/'outer_predictions.csv');roles=pd.read_csv(RUN/'roles.csv');cal=pd.read_csv(RUN/'calibration_scores.csv');inner=pd.read_csv(RUN/'inner_predictions.csv');comparison=pd.read_csv(RUN/'inner_candidate_comparison.csv');summary=json.loads((RUN/'summary.json').read_text())
    old=pd.read_csv(ROOT/'data/splits/v6_profile_development_roles.csv')
    check('Exactly 347 source/vehicle pairs scored once',len(pred)==347 and not pred.duplicated(['source','car']).any())
    outer_ok=inner_ok=cal_ok=select_ok=True
    for (source,fold),outer in pred.groupby(['source','fold']):
        test=set(outer.car)
        previous=set(old.loc[(old.source==source)&(old.fold==fold)&(old.role=='outer_development'),'car'])
        outer_ok &= test==previous
        rr=roles[(roles.source==source)&(roles.fold==fold)]
        for i,g in rr.groupby('inner'):
            groups=[set(q.car) for _,q in g.groupby('role')]
            inner_ok &= len(groups)==3 and all(not a&b for j,a in enumerate(groups) for b in groups[:j])
            if i>=0:inner_ok &= not set(g.car)&test
            else:outer_ok &= set(g.loc[g.role=='outer_development','car'])==test
        c=cal[(cal.source==source)&(cal.fold==fold)]
        pool=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').set_index('car')
        cal_ok &= len(c)>=9 and (pool.loc[c.car,'label']==0).all() and not set(c.car)&test
        expected=np.sort(c.score.to_numpy())[math.ceil(.9*(len(c)+1))-1]
        cal_ok &= np.allclose(c.threshold,expected,rtol=0,atol=1e-12) and np.allclose(outer.threshold,expected,rtol=0,atol=1e-12)
        cal_ok &= np.array_equal((outer.raw_score.to_numpy()>expected).astype(int),outer.predicted_anomaly)
        for r in outer.itertuples():
            tail=(1+sum(c.score>=r.raw_score))/(len(c)+1)
            cal_ok &= abs(tail-r.normal_tail_p)<1e-12 and abs((1-tail)-r.score)<1e-12
        g=comparison[(comparison.source==source)&(comparison.fold==fold)]
        rank=g.sort_values(['partial_auc','recall','fpr','method'],ascending=[False,False,True,True])
        chosen=rank.iloc[0].method
        select_ok &= set(outer.method)=={chosen} and sum(g.selected)==1 and g.loc[g.selected,'method'].iloc[0]==chosen
        ii=inner[(inner.source==source)&(inner.fold==fold)]
        inner_ok &= not set(ii.car)&test
        # Verify stored model selection statistics against individual inner predictions.
        from sklearn.metrics import roc_auc_score
        for row in g.itertuples():
            m=ii[ii.method==row.method];aucs=[];recs=[];fprs=[]
            for _,q in m.groupby('inner'):
                aucs.append(roc_auc_score(q.label,q.score,max_fpr=.1))
                recs.append(float(q.loc[q.label==1,'predicted_anomaly'].mean()))
                fprs.append(float(q.loc[q.label==0,'predicted_anomaly'].mean()))
            select_ok &= abs(np.mean(aucs)-row.partial_auc)<1e-12 and abs(np.mean(recs)-row.recall)<1e-12 and abs(np.mean(fprs)-row.fpr)<1e-12
    check('Outer heldout IDs match historical v6 roles',outer_ok)
    check('All inner and outer whole-vehicle roles disjoint; outer absent from selection',inner_ok)
    check('All thresholds and normal tail ranks reproduce from normal calibration only',cal_ok)
    check('Selected candidates follow frozen inner ranking and inner scores reproduce',select_ok)
    arithmetic=True
    for result in summary['results']:
        q=pred[pred.source==result['source']];y=q.label.to_numpy();s=q.score.to_numpy();p=q.predicted_anomaly.to_numpy();n1=sum(y==1);n0=sum(y==0)
        auc=(rankdata(s)[y==1].sum()-n1*(n1+1)/2)/(n0*n1)
        order=np.argsort(-s,kind='stable');yy=y[order];ss=s[order];ends=np.r_[np.flatnonzero(np.diff(ss)!=0),len(ss)-1];tp=np.cumsum(yy)[ends]
        ap=np.sum(np.diff(np.r_[0,tp/n1])*(tp/(ends+1)))
        independent={'auc':auc,'AP':ap,'TP':sum((y==1)&(p==1)),'FP':sum((y==0)&(p==1)),'TN':sum((y==0)&(p==0)),'FN':sum((y==1)&(p==0)),'recall':np.mean(p[y==1]),'fpr':np.mean(p[y==0])}
        arithmetic &= all(abs(independent[k]-result[k])<1e-12 for k in independent)
    check('Independent rank AUC AP and confusion arithmetic match all profile results',arithmetic)
    check('Development cannot enable component PASS deployment or integration',all(summary[k] is False for k in ['full_battery_ev_validation_passed','independent_final_test','production_enabled','final_integration_ready']))
    check('No individual profile meets every numeric target',not summary['all_profile_numeric_development_gates_met'] and all(not r['numeric_development_gates_met'] for r in summary['results']))
    out=ROOT/'reports/verification_v7';out.mkdir(exist_ok=True)
    (out/'summary.json').write_text(json.dumps({'checks':checks,'all_passed':True,'scope':'Result arithmetic and role isolation; not independent battery validation'},indent=2))
    print(json.dumps({'checks':len(checks),'all_passed':True}))

if __name__=='__main__':main()
