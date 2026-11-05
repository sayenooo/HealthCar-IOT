"""Six frozen candidates; nested, fit-only conditional feature augmentation."""
from pathlib import Path
import argparse,json,math,platform
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import StratifiedKFold
from conditional_response_v10 import ROOT,sha,extract,design
from develop_profiles_v7 import roles,cut,metrics,SEED
from develop_profiles_v9 import rank_candidates
GROUPS=['old','response','combined']
METHODS=[g+'__'+m for g in GROUPS for m in ['logistic','et']]
RESPONSE=[f'{target}_{pool}' for target in ['voltage_delta','temperature_delta','voltage_spread','temperature_spread'] for pool in ['median','q90','tail10']]

def response_features(X,Y,cars,ids,normal_fit):
 mask=np.isin(cars,list(normal_fit)); assert mask.any()
 unique,n=np.unique(cars[mask],return_counts=True);counts=dict(zip(unique,n));assert set(unique)==set(normal_fit),'Unsupported FIT EV'
 w=np.array([1/counts[c] for c in cars[mask]]);w*=len(w)/w.sum()
 scaler=StandardScaler().fit(X[mask],sample_weight=w);z=scaler.transform(X)
 model=Ridge(alpha=10.).fit(z[mask],Y[mask],sample_weight=w)
 mean=np.average(Y[mask],axis=0,weights=w);sd=np.maximum(np.sqrt(np.average((Y[mask]-mean)**2,axis=0,weights=w)),1e-6)
 err=np.abs(Y-model.predict(z))/sd;result=[]
 for car in ids:
  a=err[cars==car];assert len(a),'Unsupported EV: abort instead of dropping denominator'
  row=[]
  for j in range(4):
   q=a[:,j];row.extend([np.median(q),np.quantile(q,.9),np.sort(q)[-max(1,math.ceil(.1*len(q))):].mean()])
  result.append(row)
 return np.asarray(result)

def estimator(method):
 if method.endswith('logistic'):return make_pipeline(StandardScaler(),LogisticRegression(C=.1,class_weight='balanced',max_iter=5000,random_state=20261105))
 return ExtraTreesClassifier(n_estimators=300,min_samples_leaf=2,max_features=.5,class_weight='balanced',random_state=20261105,n_jobs=1)

def feature_sets(old,response):return {'old':old,'response':response,'combined':np.column_stack([old,response])}
def predicted(model,x):return model.predict_proba(x)[:,1]
def gate(m):return bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence'])

def main():
 p=argparse.ArgumentParser();p.add_argument('--raw',required=True,type=Path);p.add_argument('--cache',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
 freeze=ROOT/'protocols/feature_augmentation_v11_freeze.json';protocol=json.loads(freeze.read_text())
 for path,h in protocol['hashes'].items():assert sha(ROOT/path)==h,path
 a.cache.mkdir(parents=True,exist_ok=True);a.out.mkdir(parents=True,exist_ok=True)
 if (a.out/'summary.json').exists():raise RuntimeError('Refuse overwrite completed experiment')
 names=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text());assert not set(names)&{'car','label','source','timestamp','mileage','snippets_sampled','snippets_available'}
 oldroles=pd.read_csv(ROOT/'data/splits/v6_profile_development_roles.csv')
 inner_rows=[];outer_rows=[];selected=[];role_rows=[];choices=[];cal_rows=[];audits=[]
 for source in ['brand1','brand2','brand3']:
  extract(source,a.raw,a.cache);raw=np.load(a.cache/(source+'.npz'));X=design(raw['X']);Y=raw['Y'];cars=raw['car']
  d=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').sort_values('car').reset_index(drop=True);old=d[names].to_numpy();assert np.isfinite(old).all()
  def features(fit):return feature_sets(old,response_features(X,Y,cars,d.car,set(fit.loc[fit.label==0,'car'])))
  def record_roles(fold,inner,groups):
   sets=[set(v.car) for v in groups.values()];assert all(not sets[i]&sets[j] for i in range(len(sets)) for j in range(i))
   for role,frame in groups.items():
    role_rows.extend(dict(source=source,fold=fold,inner=inner,role=role,car=int(c),label=int(y),response_fit=bool(role=='fit' and y==0)) for c,y in zip(frame.car,frame.label))
  for fold in range(5):
   test_ids=set(oldroles.loc[(oldroles.source==source)&(oldroles.fold==fold)&(oldroles.role=='outer_development'),'car']);test=d[d.car.isin(test_ids)];pool=d[~d.car.isin(test_ids)]
   local=[]
   for inner,(i,j) in enumerate(StratifiedKFold(3,shuffle=True,random_state=SEED+fold).split(pool,pool.label)):
    fit,cal=roles(pool.iloc[i],SEED+100*fold+inner);val=pool.iloc[j];record_roles(fold,inner,{'fit':fit,'calibration':cal,'inner_validation':val});views=features(fit)
    for method in METHODS:
     v=views[method.split('__')[0]];model=estimator(method).fit(v[fit.index],fit.label);cs=predicted(model,v[cal.index]);vs=predicted(model,v[val.index]);threshold=cut(cs)
     local.extend(dict(source=source,fold=fold,inner=inner,method=method,car=int(c),label=int(y),score=float(s),threshold=threshold,predicted_anomaly=int(s>threshold)) for c,y,s in zip(val.car,val.label,vs))
   inner_rows.extend(local);rank=rank_candidates(pd.DataFrame(local));winners={g:rank[rank.method.str.startswith(g+'__')].iloc[0].method for g in GROUPS};winners['all']=rank.iloc[0].method
   for policy,winner in winners.items():choices.append(dict(source=source,fold=fold,policy=policy,method=winner))
   fit,cal=roles(pool,SEED+1000+fold);record_roles(fold,-1,{'fit':fit,'calibration':cal,'outer_development':test});views=features(fit)
   for method in METHODS:
    v=views[method.split('__')[0]];model=estimator(method).fit(v[fit.index],fit.label);cs=predicted(model,v[cal.index]);ts=predicted(model,v[test.index]);threshold=cut(cs)
    cal_rows.extend(dict(source=source,fold=fold,method=method,car=int(c),score=float(s),threshold=threshold) for c,s in zip(cal.car,cs))
    for car,y,s in zip(test.car,test.label,ts):
     row=dict(source=source,fold=fold,method=method,car=int(car),label=int(y),raw_score=float(s),score=float(1-(1+np.sum(cs>=s))/(len(cs)+1)),threshold=threshold,predicted_anomaly=int(s>threshold))
     outer_rows.append(row)
     for policy,winner in winners.items():
      if method==winner:selected.append(dict(policy=policy,**row))
   print(json.dumps(dict(source=source,fold=fold,winners=winners)),flush=True)
   for filename,rows in [('inner_predictions.csv',inner_rows),('outer_all.csv',outer_rows),('outer_selected.csv',selected),('roles.csv',role_rows),('selection.csv',choices),('calibration.csv',cal_rows)]:pd.DataFrame(rows).to_csv(a.out/filename,index=False)
  audits.append(json.loads((a.cache/(source+'.json')).read_text()))
 results=[]
 for (source,policy),g in pd.DataFrame(selected).groupby(['source','policy']):
  assert len(g)==g.car.nunique();m=metrics(g.label,g.score,g.predicted_anomaly);results.append(dict(source=source,policy=policy,gates_met=gate(m),**m))
 pd.DataFrame(results).to_csv(a.out/'comparison.csv',index=False)
 summary=dict(status='NESTED_DEVELOPMENT_ONLY',full_battery_ev_validation_passed=False,independent_final_test=False,source_evs=347,primary_policy='all',results=results,source_audits=audits,protocol_sha256=sha(freeze),all_profile_primary_gates_met=all(m['gates_met'] for m in results if m['policy']=='all'),versions={'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__},scope='All347EVs exposed. Six finite candidates. All transforms refitted on normal FIT EVs inside every inner and final split. No outer outcome selection. No DTI test.')
 (a.out/'summary.json').write_text(json.dumps(summary,indent=2));print('COMPLETED',flush=True)
if __name__=='__main__':main()
