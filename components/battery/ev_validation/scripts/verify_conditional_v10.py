"""Independent checks of the v10 saved development run and isolation properties."""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score,confusion_matrix
from conditional_response_v10 import residuals,aggregate,sha,ROOT
from develop_profiles_v7 import roles,SEED
out=Path(sys.argv[1]);p=pd.read_csv(out/'predictions.csv');summary=json.loads((out/'summary.json').read_text());checks=[]
def check(name,ok):
 assert bool(ok),name
 checks.append(name)
f=ROOT/'protocols/conditional_response_v10_freeze.json'
for name,digest in json.loads(f.read_text())['hashes'].items():check('frozen:'+name,sha(ROOT/name)==digest)
check('protocol identity',sha(f)==summary['protocol_sha256'])
check('8 variants',p.variant.nunique()==8)
rr=pd.read_csv(out/'roles.csv');old=pd.read_csv(ROOT/'data/splits/v6_profile_development_roles.csv')
for source,n in [('brand1',198),('brand2',49),('brand3',100)]:
 data=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').sort_values('car').reset_index(drop=True)
 for fold in range(5):
  ids=set(old.loc[(old.source==source)&(old.fold==fold)&(old.role=='outer_development'),'car']);fit,cal=roles(data[~data.car.isin(ids)],SEED+1000+fold)
  r=rr[(rr.source==source)&(rr.fold==fold)]
  for role,expected in [('fit',set(fit.car)),('calibration',set(cal.car)),('outer_development',ids)]:check(f'{source}/{fold}/{role}',set(r[r.role==role].car)==expected)
 for variant,g in p[p.source==source].groupby('variant'):
  check(f'coverage:{source}:{variant}',len(g)==g.car.nunique()==n)
  tn,fp,fn,tp=confusion_matrix(g.label,g.predicted_anomaly,labels=[0,1]).ravel()
  m=next(m for m in summary['results'] if m['source']==source and m['variant']==variant)
  for key,value in [('auc',roc_auc_score(g.label,g.score)),('AP',average_precision_score(g.label,g.score)),('recall',tp/(tp+fn)),('fpr',fp/(fp+tn))]:check(f'metric:{source}:{variant}:{key}',abs(m[key]-value)<1e-12)
rng=np.random.default_rng(7);x=rng.normal(size=(120,5));y=rng.normal(size=(120,4));cars=np.repeat(np.arange(6),20)
for method in ['constant','ridge']:
 s=residuals(x,y,cars,{0,1,2},method);xx=x.copy();yy=y.copy();xx[cars==5]*=100;yy[cars==5]+=500
 t=residuals(xx,yy,cars,{0,1,2},method)
 check('outer perturbation isolation:'+method,np.allclose(s[cars!=5],t[cars!=5]))
check('tail pooling',aggregate(np.zeros(10),np.arange(10),np.arange(10),[0],'full','tail10')[0]==9)
check('missing EV abstains',np.isnan(aggregate(cars,np.ones(120),np.arange(120),[99],'full','q90')[0]))
check('no full PASS',summary['full_battery_ev_validation_passed'] is False and summary['independent_test'] is False)
result={'passed':len(checks),'all_passed':True,'checks':checks};(out/'verification.json').write_text(json.dumps(result,indent=2));print(json.dumps({'passed':len(checks),'all_passed':True}))
