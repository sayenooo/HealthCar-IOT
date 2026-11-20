"""Frozen, normal-fit-only conditional response development experiment. No external test."""
from pathlib import Path
import argparse, collections, hashlib, json, tarfile, math, platform
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from restricted_source_reader import load
from develop_profiles_v7 import roles, cut, metrics, SEED
ROOT=Path(__file__).resolve().parents[1]
CHANNELS=['volt','current','soc','max_single_volt','min_single_volt','max_temp','min_temp','timestamp']

def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  while b:=f.read(2**20):h.update(b)
 return h.hexdigest()

def extract(source, rawdir, cache):
 target=cache/(source+'.npz'); meta=cache/(source+'.json')
 if target.exists():
  m=json.loads(meta.read_text());assert m['cache_sha256']==sha(target)
  assert m['extractor_sha256']==sha(__file__)
  return
 spec=next(x for x in json.loads((ROOT/'data/source_audit/fault_metadata.json').read_text())['files'] if source in x['name'])
 archive=rawdir/spec['name']; h=hashlib.md5()
 with archive.open('rb') as f:
  while b:=f.read(2**20):h.update(b)
 assert archive.stat().st_size==spec['size'] and h.hexdigest()==spec['computed_md5']
 cars=[]; xx=[]; yy=[]; ranks=[]; hashes=[]; qc=collections.Counter(); owners={}; cross=set(); columns=None
 with tarfile.open(archive,'r|gz') as tar:
  for member in tar:
   if not member.isfile() or not member.name.endswith('.pkl'):continue
   obj=load(tar.extractfile(member).read())
   if member.name.endswith('column.pkl'):columns=obj;continue
   a,metadata=obj;qc['raw']+=1
   if a.shape!=(128,8) or not np.isfinite(a).all():qc['bad_shape_or_nonfinite']+=1;continue
   if not np.all(np.diff(a[:,7])>0):qc['bad_time']+=1;continue
   # Do not repair inverted extrema or silently treat them as normal.
   if np.any(a[:,3]<a[:,4]) or np.any(a[:,5]<a[:,6]):qc['inverted_extrema']+=1;continue
   car=int(metadata['car']); digest=hashlib.sha256(np.ascontiguousarray(a[:,:7],dtype='<f8').tobytes()).digest()
   if digest in owners and owners[digest]!=car:cross.add(digest)
   owners.setdefault(digest,car)
   temp=(a[:,5]+a[:,6])/2
   x=[a[:,1].mean(),a[:,2].mean(),a[:,1].std(),a[-1,2]-a[0,2],a[0,0],temp[0]]
   y=[a[-1,0]-a[0,0],temp[-1]-temp[0],(a[:,3]-a[:,4]).mean(),(a[:,5]-a[:,6]).mean()]
   cars.append(car);xx.append(x);yy.append(y);hashes.append(digest)
   ranks.append(int(hashlib.sha256(member.name.encode()).hexdigest()[:16],16))
   if qc['raw']%100000==0:print(source,dict(qc),flush=True)
 assert list(columns)==CHANNELS
 keep=np.array([d not in cross for d in hashes]);qc['cross_vehicle_duplicates_removed']=int((~keep).sum());qc['clean']=int(keep.sum())
 np.savez_compressed(target,car=np.array(cars)[keep],X=np.array(xx)[keep],Y=np.array(yy)[keep],rank=np.array(ranks,dtype=np.uint64)[keep])
 meta.write_text(json.dumps(dict(source=source,archive_sha256=sha(archive),cache_sha256=sha(target),extractor_sha256=sha(__file__),qc=dict(qc)),indent=2))
 print(source,dict(qc),'extracted',flush=True)

def design(x):
 # Fixed quadratic operating-point response, with causal initial state.
 z=x.copy();return np.column_stack([z,z[:,0]*z[:,1],z[:,0]**2,z[:,1]**2])

def residuals(X,Y,cars,fit_ids,method):
 mask=np.isin(cars,list(fit_ids)); assert mask.any()
 unique,n=np.unique(cars[mask],return_counts=True);counts=dict(zip(unique,n))
 w=np.array([1/counts[c] for c in cars[mask]]);w*=len(w)/w.sum()
 scale=StandardScaler().fit(X[mask],sample_weight=w);z=scale.transform(X)
 mean=np.average(Y[mask],axis=0,weights=w)
 if method=='ridge':
  model=Ridge(alpha=10.).fit(z[mask],Y[mask],sample_weight=w);pred=model.predict(z)
 else:pred=np.broadcast_to(mean,Y.shape)
 # Fit-only response variance; no calibration or outer data enters transforms.
 sd=np.sqrt(np.average((Y[mask]-mean)**2,axis=0,weights=w));sd=np.maximum(sd,1e-6)
 return np.max(np.abs(Y-pred)/sd,axis=1)

def aggregate(cars,scores,ranks,ids,scope,pool):
 out=[]
 for car in ids:
  idx=np.flatnonzero(cars==car)
  if scope=='sample256':idx=idx[np.argsort(ranks[idx],kind='stable')[:256]]
  if not len(idx):out.append(np.nan);continue
  a=scores[idx]
  if pool=='q90':value=np.quantile(a,.9)
  else:value=np.sort(a)[-max(1,math.ceil(.1*len(a))):].mean()
  out.append(float(value))
 return np.array(out)

def main():
 p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--cache',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 freeze=json.loads((ROOT/'protocols/conditional_response_v10_freeze.json').read_text())
 for path,digest in freeze['hashes'].items():assert sha(ROOT/path)==digest,path
 a.cache.mkdir(parents=True,exist_ok=True);a.out.mkdir(parents=True,exist_ok=True)
 if (a.out/'summary.json').exists():raise RuntimeError('Refuse overwrite completed experiment')
 old=pd.read_csv(ROOT/'data/splits/v6_profile_development_roles.csv');rows=[];role_rows=[];audit=[]
 for source in ['brand1','brand2','brand3']:
  extract(source,a.raw,a.cache);d=np.load(a.cache/(source+'.npz'));cars=d['car'];X=design(d['X']);Y=d['Y'];rank=d['rank']
  data=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').sort_values('car').reset_index(drop=True)
  assert set(cars)<=set(data.car)
  for fold in range(5):
   ids=set(old.loc[(old.source==source)&(old.fold==fold)&(old.role=='outer_development'),'car'])
   test=data[data.car.isin(ids)];fit,cal=roles(data[~data.car.isin(ids)],SEED+1000+fold)
   normal=set(fit.loc[fit.label==0,'car']);assert not(normal&set(cal.car) or normal&ids or set(cal.car)&ids)
   for name,frame in [('fit',fit),('calibration',cal),('outer_development',test)]:
    role_rows.extend(dict(source=source,fold=fold,role=name,car=int(c),label=int(y)) for c,y in zip(frame.car,frame.label))
   for method in ['constant','ridge']:
    scores=residuals(X,Y,cars,normal,method)
    for scope in ['sample256','full']:
     for pool in ['q90','tail10']:
      variant='_'.join([method,scope,pool]);cs=aggregate(cars,scores,rank,cal.car,scope,pool);ts=aggregate(cars,scores,rank,test.car,scope,pool)
      assert np.isfinite(cs).all(),'Calibration EV without clean data: cannot calibrate'
      threshold=cut(cs)
      for car,y,s in zip(test.car,test.label,ts):
       supported=bool(np.isfinite(s));tail=(1+int(np.sum(cs>=s)))/(len(cs)+1) if supported else 1.
       rows.append(dict(source=source,fold=fold,variant=variant,car=int(car),label=int(y),raw_score=float(s) if supported else None,score=1-tail,threshold=threshold,predicted_anomaly=int(s>threshold) if supported else 0,supported=supported))
   print(source,'fold',fold,'scored',flush=True)
  audit.append(json.loads((a.cache/(source+'.json')).read_text()))
  pd.DataFrame(rows).to_csv(a.out/'predictions.csv',index=False)
 results=[]
 for (source,variant),g in pd.DataFrame(rows).groupby(['source','variant']):
  assert len(g)==g.car.nunique()
  m=metrics(g.label,g.score,g.predicted_anomaly);m.update(source=source,variant=variant,unsupported=int((~g.supported).sum()))
  m['gates_met']=bool(m['auc']>=.75 and m['recall']>=.7 and m['fpr']<=.1 and m['AP']>m['prevalence'] and m['unsupported']==0);results.append(m)
 pd.DataFrame(results).to_csv(a.out/'comparison.csv',index=False);pd.DataFrame(role_rows).to_csv(a.out/'roles.csv',index=False)
 result=dict(status='DEVELOPMENT_ONLY',full_battery_ev_validation_passed=False,independent_test=False,selection='No winner selected using outer outcomes; all eight fixed comparisons reported',results=results,source_audits=audit,protocol_sha256=sha(ROOT/'protocols/conditional_response_v10_freeze.json'),versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__))
 (a.out/'summary.json').write_text(json.dumps(result,indent=2));print('COMPLETED',flush=True)
if __name__=='__main__':main()

