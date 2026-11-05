"""Check saved v11 identities, roles, arithmetic, thresholds, selection and isolation."""
from pathlib import Path
import sys,json,math
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score,confusion_matrix
from feature_augmentation_v11 import ROOT,sha,response_features,METHODS
def read_csv(path):
 return pd.read_csv(path,float_precision="round_trip")
out=Path(sys.argv[1]);summary=json.loads((out/'summary.json').read_text());checks=[]
def check(name,ok):
 assert bool(ok),name
 checks.append(name)
freeze=ROOT/'protocols/feature_augmentation_v11_freeze.json'
for p,h in json.loads(freeze.read_text())['hashes'].items():
 actual=ROOT/p
 if p=='scripts/conditional_response_v10.py':
  snapshot=ROOT/'reference/v11/conditional_response_v10.as_run.py'
  check('frozen:'+p,sha(snapshot)==h and snapshot.read_bytes()==actual.read_bytes()+b'\n')
 else:check('frozen:'+p,sha(actual)==h)
check('protocol identity',sha(freeze)==summary['protocol_sha256'])
i=read_csv(out/'inner_predictions.csv');allp=read_csv(out/'outer_all.csv');p=read_csv(out/'outer_selected.csv');r=read_csv(out/'roles.csv');sel=read_csv(out/'selection.csv');cal=read_csv(out/'calibration.csv')
check('six candidates',set(allp.method)==set(METHODS))
old=read_csv(ROOT/'data/splits/v6_profile_development_roles.csv')
for (source,fold),g in r.groupby(['source','fold']):
 outer=set(g[(g.inner==-1)&(g.role=='outer_development')].car)
 expected=set(old[(old.source==source)&(old.fold==fold)&(old.role=='outer_development')].car);check(f'outer roles {source}/{fold}',outer==expected)
 for inner,q in g.groupby('inner'):
  sets=[set(z.car) for _,z in q.groupby('role')]
  check(f'disjoint {source}/{fold}/{inner}',all(not sets[a]&sets[b] for a in range(len(sets)) for b in range(a)))
  check(f'normal response fit {source}/{fold}/{inner}',(q.response_fit==((q.role=='fit')&(q.label==0))).all())
  check(f'normal calibration {source}/{fold}/{inner}',q[q.role=='calibration'].label.eq(0).all())
  if inner!=-1:check(f'no outer inner leakage {source}/{fold}/{inner}',not set(q.car)&outer)
 local=i[(i.source==source)&(i.fold==fold)];ranking=[]
 for method,q in local.groupby('method'):
  auc=np.mean([roc_auc_score(z.label,z.score) for _,z in q.groupby('inner')]);ap=np.mean([average_precision_score(z.label,z.score) for _,z in q.groupby('inner')]);pa=np.mean([roc_auc_score(z.label,z.score,max_fpr=.1) for _,z in q.groupby('inner')]);fpr=q[q.label==0].predicted_anomaly.mean();rec=q[q.label==1].predicted_anomaly.mean();prev=q.label.mean()
  feasible=fpr<=.1 and auc>=.75 and ap>prev;violation=max(fpr-.1,0)+max(.75-auc,0)+max(prev-ap,0)
  ranking.append(((not feasible,violation,-rec,-pa,fpr,method),method))
 ranked=[m for _,m in sorted(ranking)]
 for row in sel[(sel.source==source)&(sel.fold==fold)].itertuples():
  expected=next(m for m in ranked if row.policy=='all' or m.startswith(row.policy+'__'));check(f'inner selection {source}/{fold}/{row.policy}',row.method==expected)
  chosen=p[(p.source==source)&(p.fold==fold)&(p.policy==row.policy)];base=allp[(allp.source==source)&(allp.fold==fold)&(allp.method==expected)]
  check(f'selected predictions {source}/{fold}/{row.policy}',chosen[['car','label','raw_score','score','predicted_anomaly']].reset_index(drop=True).equals(base[['car','label','raw_score','score','predicted_anomaly']].reset_index(drop=True)))
for (source,fold,method),g in cal.groupby(['source','fold','method']):
 a=np.sort(g.score.to_numpy());rank=math.ceil((len(a)+1)*.9);threshold=a[rank-1] if rank<=len(a) else np.inf
 q=allp[(allp.source==source)&(allp.fold==fold)&(allp.method==method)]
 check(f'threshold {source}/{fold}/{method}',np.allclose(q.threshold,threshold,atol=1e-14,rtol=0))
 check(f'decision {source}/{fold}/{method}',np.array_equal(q.predicted_anomaly,q.raw_score>threshold))
 scores=[1-(1+np.sum(a>=v))/(len(a)+1) for v in q.raw_score]
 check(f'tail rank {source}/{fold}/{method}',np.allclose(q.score,scores,atol=1e-14))
for (source,policy),g in p.groupby(['source','policy']):
 expected={'brand1':198,'brand2':49,'brand3':100}[source];check(f'coverage {source}/{policy}',len(g)==g.car.nunique()==expected)
 tn,fp,fn,tp=confusion_matrix(g.label,g.predicted_anomaly,labels=[0,1]).ravel();m=next(z for z in summary['results'] if z['source']==source and z['policy']==policy)
 for key,value in [('auc',roc_auc_score(g.label,g.score)),('AP',average_precision_score(g.label,g.score)),('recall',tp/(tp+fn)),('fpr',fp/(fp+tn))]:check(f'metric {source}/{policy}/{key}',abs(m[key]-value)<1e-12)
 expected_gate=m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence'];check(f'gates {source}/{policy}',bool(expected_gate)==m['gates_met'])
rng=np.random.default_rng(81);cars=np.repeat(np.arange(8),20);x=rng.normal(size=(160,9));y=rng.normal(size=(160,4));ids=np.arange(8)
a=response_features(x,y,cars,ids,{0,1,2});xx=x.copy();yy=y.copy();xx[cars>=6]*=50;yy[cars>=6]+=300;b=response_features(xx,yy,cars,ids,{0,1,2});check('outer perturbation isolation',np.allclose(a[:6],b[:6]));check('response dimensions',a.shape==(8,12))
check('development boundary',summary['full_battery_ev_validation_passed'] is False and summary['independent_final_test'] is False)
res={'passed':len(checks),'all_passed':True,'checks':checks};(out/'verification.json').write_text(json.dumps(res,indent=2));print(json.dumps({'passed':len(checks),'all_passed':True}))
