"""Audited, vehicle-held-out thermal experiments. Run from any directory."""
from pathlib import Path
import json,hashlib,platform
import numpy as np
import pandas as pd
import sklearn,joblib
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results'
CFG=json.loads((ROOT/'protocol.json').read_text());VEH=CFG['vehicles']
FEATURES=['temp','slope','stator','speed','ambient','aux','air_delta','motor_delta']
CHECKS=[]
def check(name,ok,detail=''):
 CHECKS.append(dict(check=name,passed=bool(ok),detail=str(detail)))
 if not ok: raise AssertionError(name+': '+str(detail))
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False,default=str),encoding='utf8')
def build_data():
 allgrids=[];audit=[];signal_audit=[]
 for m in json.loads((ROOT/'data/source_manifest.json').read_text()):
  p=ROOT/m['path'];check(m['asset_id']+' raw hash',hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'])
  raw=pd.read_parquet(p);asset=m['asset_id'];check(asset+' identity',set(raw.vehicle_id)=={asset})
  sorted_before=raw.time.is_monotonic_increasing
  parts={}
  for sid,(name,lo,hi,ttl) in CFG['signals'].items():
   d=raw.loc[raw.value_id==int(sid),['time','value']].sort_values('time').copy()
   missing=int(d.time.isna().sum());d=d.dropna(subset=['time'])
   conf=d.groupby('time').value.nunique(dropna=False);bad_times=conf[conf>1].index
   duplicates=int(d.time.duplicated().sum());d=d.drop_duplicates('time',keep='last')
   invalid=(~np.isfinite(d.value))|(d.value<lo)|(d.value>hi)|d.time.isin(bad_times)
   signal_audit.append(dict(asset_id=asset,signal=name,source_rows=int((raw.value_id==int(sid)).sum()),invalid_range_or_conflict=int(invalid.sum()),duplicate_timestamps=duplicates,conflicting_timestamps=len(bad_times),missing_time=missing,minimum=float(d.value.min()),maximum=float(d.value.max()),ttl_s=ttl))
   d.loc[invalid,'value']=np.nan
   parts[name]=d
  temp=parts['temp'];segments=(temp.time.diff().dt.total_seconds().fillna(31)>30).cumsum()
  frames=[]
  for seq,(_,s) in enumerate(temp.groupby(segments)):
   start=s.time.iloc[0].ceil('10s');end=s.time.iloc[-1].floor('10s')
   if end<start: continue
   g=pd.DataFrame({'time':pd.date_range(start,end,freq='10s')});g['asset_id']=asset;g['session_id']=f'{asset}_{seq:05d}'
   for sid,(name,lo,hi,ttl) in CFG['signals'].items():
    d=parts[name].rename(columns={'time':name+'_source_time','value':name})
    z=pd.merge_asof(g[['time']],d,left_on='time',right_on=name+'_source_time',direction='backward')
    age=(z.time-z[name+'_source_time']).dt.total_seconds()
    valid=age.ge(0)&age.le(ttl)&z[name+'_source_time'].ge(s.time.iloc[0])
    g[name]=z[name].where(valid).to_numpy();g[name+'_age_s']=age.to_numpy();g[name+'_source_time']=z[name+'_source_time'].to_numpy()
   frames.append(g)
  g=pd.concat(frames,ignore_index=True)
  for name in ['temp','stator','speed','ambient','aux']:
   check(asset+' no future '+name,((g[name+'_source_time']<=g.time)|g[name+'_source_time'].isna()).all())
  audit.append(dict(asset_id=asset,raw_rows=len(raw),source_sorted=bool(sorted_before),source_min=raw.time.min(),source_max=raw.time.max(),sessions=g.session_id.nunique(),grid_rows=len(g),complete_rows=int(g[['temp','stator','speed','ambient','aux']].notna().all(axis=1).sum())))
  allgrids.append(g);print(asset,'grid',len(g),'complete',audit[-1]['complete_rows'],flush=True)
 pd.DataFrame(audit).to_csv(OUT/'source_audit.csv',index=False);pd.DataFrame(signal_audit).to_csv(OUT/'signal_audit.csv',index=False)
 grid=pd.concat(allgrids,ignore_index=True);grid.to_parquet(ROOT/'data/processed/thermal_grid_10s.parquet',index=False)
 return grid

def base_features(g):
 g=g.sort_values(['session_id','time']).copy();by=g.groupby('session_id',sort=False)
 g['slope']=(g.temp-by.temp.shift(3))/30
 g['air_delta']=g.temp-g.ambient;g['motor_delta']=g.stator-g.temp
 # A slope requires four consecutive valid temperature snapshots; never bridge invalid values.
 good=by.temp.transform(lambda s:s.notna().rolling(4).sum().eq(4))
 g.loc[~good,'slope']=np.nan
 return g

def samples(grid):
 b=base_features(grid);out=[]
 for h in [10]+CFG['horizons_seconds']:
  # At issue time t, predict the snapshot t+h; monitoring is the h=10 task, assessed at target_time.
  s=b.copy();by=s.groupby('session_id',sort=False)
  s['truth']=by.temp.shift(-h//10);s['target_time']=by.time.shift(-h//10)
  s['target_source_time']=by.temp_source_time.shift(-h//10)
  # Entire future span must have observed temperature; no target bridges a data outage.
  good=np.ones(len(s),dtype=bool)
  for k in range(h//10+1):good &= by.temp.shift(-k).notna().to_numpy()
  s=s.loc[good&s[FEATURES].notna().all(axis=1)].copy();s['horizon_s']=h;s['delta']=s.truth-s.temp
  check('horizon exact '+str(h),((s.target_time-s.time).dt.total_seconds()==h).all())
  check('labels future '+str(h),(s.target_source_time>s.time).all())
  out.append(s)
 d=pd.concat(out,ignore_index=True);d.to_parquet(ROOT/'data/processed/samples.parquet',index=False)
 return d

def fit_candidates(train):
 X=train[FEATURES].to_numpy(float);y=train.delta.to_numpy(float)
 ridge=make_pipeline(StandardScaler(),Ridge(alpha=10)).fit(X,y)
 forest=RandomForestRegressor(n_estimators=100,min_samples_leaf=15,max_features=1.,random_state=2026,n_jobs=1).fit(X,y)
 return {'persistence':None,'linear_trend_30s':None,'ridge_delta':ridge,'random_forest_delta':forest}
def predict(name,model,d,h):
 if name=='persistence':return d.temp.to_numpy(float)
 if name=='linear_trend_30s':return (d.temp+h*d.slope).to_numpy(float)
 return d.temp.to_numpy(float)+model.predict(d[FEATURES].to_numpy(float))
def macro_mae(d,p):
 z=pd.DataFrame({'session_id':d.session_id.to_numpy(),'err':np.abs(d.truth.to_numpy()-p)})
 return float(z.groupby('session_id').err.mean().mean())
def quantile(err,q):
 rank=min(len(err),int(np.ceil((len(err)+1)*q)))
 return float(np.sort(np.asarray(err))[rank-1])
def episode_trace(d,p,threshold):
 # Opens on the third consecutive excursion, with no overlapping notifications.
 logs=[];ids=[];streak=inside=0;active=False;last=None;lastsession=None;event=0
 for row,estimate in zip(d.itertuples(),p):
  if lastsession!=row.session_id or last is None or (row.target_time-last).total_seconds()!=10:
   streak=inside=0;active=False
  excursion=abs(row.truth-estimate)>threshold
  streak=streak+1 if excursion else 0;inside=0 if excursion else inside+1
  opened=not active and streak>=3
  if opened:active=True;event+=1;logs.append(dict(asset_id=row.asset_id,session_id=row.session_id,time=row.target_time,issue_time=row.time,residual_c=row.truth-estimate,threshold_c=threshold,episode_id=event,reason='three_consecutive_unusual_temperature_residuals'))
  if active and inside>=2:active=False;streak=0
  ids.append(event if active else 0);last=row.target_time;lastsession=row.session_id
 return logs,ids

def evaluate(data):
 rows=[];valrows=[];predictions=[];bundles=[];episodes=[];roles=[]
 for i,test in enumerate(VEH):
  role=VEH[(i+1)%len(VEH)];train_assets=[v for v in VEH if v not in (test,role)]
  for h in [10]+CFG['horizons_seconds']:
   d=data[data.horizon_s==h];tr=d[d.asset_id.isin(train_assets)].copy();v=d[d.asset_id==role].copy();te=d[d.asset_id==test].copy()
   ordered=v.groupby('session_id').time.min().sort_values().index.tolist();select_sessions=ordered[::2];cal_sessions=ordered[1::2]
   va=v[v.session_id.isin(select_sessions)].copy();ca=v[v.session_id.isin(cal_sessions)].copy()
   check(f'{test} h{h} nonempty roles',min(len(tr),len(va),len(ca),len(te))>0)
   check(f'{test} h{h} no overlap',not(set(tr.asset_id)&set(te.asset_id)) and not(set(va.session_id)&set(ca.session_id)))
   models=fit_candidates(tr);vp={n:predict(n,m,va,h) for n,m in models.items()};scores={n:macro_mae(va,p) for n,p in vp.items()}
   best=min(scores,key=scores.get);selected=best if scores[best]<=.95*scores['persistence'] else 'persistence'
   for n in models:valrows.append(dict(test_asset=test,horizon_s=h,model=n,validation_macro_session_mae_c=scores[n],selected=n==selected))
   cp=predict(selected,models[selected],ca,h);err=np.abs(ca.truth.to_numpy()-cp);q90=quantile(err,.90)
   threshold=None;calrate=None
   if h==10:
    for q in [.9,.95,.99,.995,.999,1.]:
     threshold=max(.1,quantile(err,q));log,_=episode_trace(ca,cp,threshold);calrate=len(log)/(len(ca)*10/3600)
     if calrate<=2:break
   roles.append(dict(test_asset=test,horizon_s=h,train_assets=train_assets,selection_asset=role,selection_sessions=select_sessions,calibration_sessions=cal_sessions,train_n=len(tr),select_n=len(va),calibrate_n=len(ca),test_n=len(te),selected=selected,q90_c=q90,episode_threshold_c=threshold,calibration_episodes_per_hour=calrate))
   bundle=dict(test_asset=test,horizon_s=h,name=selected,model=models[selected],q90=q90,threshold=threshold,features=FEATURES,domain='TUM_CUPRA_Born_observed_coolant_inverter_inlet',model_version='thermal-v1',source_commit=CFG['commit'])
   (OUT/'models').mkdir(exist_ok=True);joblib.dump(bundle,OUT/'models'/f'{test}_h{h}.joblib');bundles.append(bundle)
   for n,m in models.items():
    p=predict(n,m,te,h);z=te[['asset_id','session_id','time','target_time','target_source_time','temp','truth','speed','aux']].copy();z['prediction']=p;z['test_asset']=test;z['horizon_s']=h;z['model']=n;z['selected']=n==selected;z['lower']=p-q90 if n==selected else np.nan;z['upper']=p+q90 if n==selected else np.nan
    if n==selected:
     coverage=float((np.abs(te.truth.to_numpy()-p)<=q90).mean())
     z['episode_id']=0
     if h==10:
      elog,eids=episode_trace(te,p,threshold);z['episode_id']=eids;episodes+=elog
      rate=len(elog)/(len(te)*10/3600)
     else:rate=np.nan
    else:coverage=np.nan;rate=np.nan
    rows.append(dict(test_asset=test,horizon_s=h,model=n,selected=n==selected,n=len(te),mae_c=float(np.abs(te.truth.to_numpy()-p).mean()),macro_session_mae_c=macro_mae(te,p),interval_coverage=coverage,interval_width_c=2*q90 if n==selected else np.nan,notification_episodes_per_hour=rate))
    predictions.append(z)
   print(test,'h',h,'selected',selected,'validation',scores[selected],flush=True)
 pd.DataFrame(rows).to_csv(OUT/'test_metrics.csv',index=False);pd.DataFrame(valrows).to_csv(OUT/'validation_comparison.csv',index=False)
 preds=pd.concat(predictions,ignore_index=True);preds.to_parquet(OUT/'predictions.parquet',index=False)
 pd.DataFrame(episodes,columns=['asset_id','session_id','time','issue_time','residual_c','threshold_c','episode_id','reason']).to_csv(OUT/'episodes.csv',index=False)
 dump(OUT/'roles_and_calibration.json',roles)
 return preds,bundles

class StreamFeatures:
 """Receives completed as-of snapshots. Reject invalid or unordered input and reset history."""
 def __init__(self):self.history=[];self.session=None;self.last=None
 def push(self,row):
  t=pd.Timestamp(row['time']);session=row['session_id'];names=['temp','stator','speed','ambient','aux']
  if self.last is not None and t<=self.last:return None,'non_increasing_time'
  gap=self.last is not None and (t-self.last).total_seconds()!=10
  if session!=self.session or gap:self.history=[]
  self.session=session;self.last=t
  if 'temp' not in row or not np.isfinite(row['temp']):self.history=[];return None,'insufficient_data'
  if row.get('temp_age_s',np.inf)>7.5 or row.get('temp_age_s',-1)<0:self.history=[];return None,'stale_or_future_input'
  # A missing auxiliary signal prevents this output, but does not erase valid temperature history.
  self.history.append(dict(row));self.history=self.history[-4:]
  if any(k not in row or not np.isfinite(row[k]) for k in names):return None,'insufficient_data'
  if any(row.get(k+'_age_s',np.inf)>CFG['signals'][str(sid)][3] or row.get(k+'_age_s',-1)<0 for sid,(k,*_) in CFG['signals'].items()):return None,'stale_or_future_input'
  if len(self.history)<4:return None,'warmup'
  a=dict(row);a['slope']=(row['temp']-self.history[0]['temp'])/30;a['air_delta']=row['temp']-row['ambient'];a['motor_delta']=row['stator']-row['temp']
  return a,'ok'

def replay_and_checks(grid,data,preds,bundles):
 # Form every feature sequentially; prediction only uses features available at issue time.
 streamrows=[];quality=[]
 for asset,g in grid.groupby('asset_id',sort=False):
  sf=StreamFeatures()
  for row in g.sort_values('time').to_dict('records'):
   f,status=sf.push(row)
   if f is not None:streamrows.append(f)
   else:quality.append(dict(asset_id=asset,session_id=row['session_id'],time=row['time'],status=status))
 stream=pd.DataFrame(streamrows);stream.to_parquet(OUT/'replay_features.parquet',index=False);pd.DataFrame(quality).to_csv(OUT/'input_quality_log.csv',index=False)
 ref=base_features(grid);ref=ref.loc[ref[FEATURES].notna().all(axis=1)]
 pair=ref.merge(stream,on=['asset_id','session_id','time'],suffixes=('_offline','_replay'),validate='one_to_one')
 check('all sequential features emitted',len(pair)==len(ref)==len(stream))
 for f in FEATURES:check('sequential feature '+f,np.allclose(pair[f+'_offline'],pair[f+'_replay'],atol=1e-12))
 eventpath=OUT/'healthcar_thermal_events.jsonl';n_events=0
 with eventpath.open('w',encoding='utf8') as writer:
  for b in bundles:
   te=data[(data.asset_id==b['test_asset'])&(data.horizon_s==b['horizon_s'])]
   replay=te[['asset_id','session_id','time']].merge(stream,on=['asset_id','session_id','time'],validate='one_to_one').sort_values(['session_id','time'])
   p=predict(b['name'],b['model'],replay,b['horizon_s'])
   offline=preds[(preds.test_asset==b['test_asset'])&(preds.horizon_s==b['horizon_s'])&preds.selected].sort_values(['session_id','time'])
   check(b['test_asset']+' replay prediction h'+str(b['horizon_s']),np.allclose(p,offline.prediction,atol=1e-12))
   # Execute the public prediction path one record at a time on a fixed sample.
   idx=np.unique(np.linspace(0,len(replay)-1,min(16,len(replay))).astype(int));single=np.array([predict(b['name'],b['model'],replay.iloc[[k]],b['horizon_s'])[0] for k in idx])
   check(b['test_asset']+' single-record prediction h'+str(b['horizon_s']),np.allclose(p[idx],single,atol=1e-10))
   for row,estimate in zip(replay.itertuples(),p):
    h=b['horizon_s'];rec=dict(schema_version='healthcar.component-result.v1',asset_id=row.asset_id,component_id='thermal_inverter_coolant_inlet',task='temperature_monitoring_expectation' if h==10 else 'temperature_forecast',issued_at=row.time.isoformat(),target_time=(row.time+pd.Timedelta(seconds=h)).isoformat(),target=CFG['target'],horizon_s=h,value=float(estimate),unit='degC',uncertainty=dict(nominal_coverage=.90,lower=float(estimate-b['q90']),upper=float(estimate+b['q90']),calibration='separate vehicle sessions; empirical'),input_quality='ok',model_version=b['model_version'],method=b['name'],validation_scope=b['domain'],recommendation='Наблюдать тепловую реакцию; прогноз сам по себе не подтверждает неисправность или перегрев.')
    writer.write(json.dumps(rec,ensure_ascii=False,allow_nan=False)+'\n');n_events+=1
 # Quality events preserve source identity and expose why no result was issued.
 with (OUT/'healthcar_thermal_quality.jsonl').open('w',encoding='utf8') as writer:
  for row in quality:writer.write(json.dumps(dict(asset_id=row['asset_id'],component_id='thermal_inverter_coolant_inlet',issued_at=pd.Timestamp(row['time']).isoformat(),input_quality=row['status'],value=None,recommendation='Недостаточно свежих данных; восстановить сигналы перед интерпретацией.'),ensure_ascii=False)+'\n')
 # Meaningful failure cases and future independence.
 good=grid[grid[['temp','stator','speed','ambient','aux']].notna().all(axis=1)].iloc[0].to_dict();good.update(session_id='test')
 def sequence():
  a=[]
  for i in range(5):
   r=dict(good);r['time']=pd.Timestamp('2020-01-01')+pd.Timedelta(seconds=i*10);r['temp']=10+i; r.update({k+'_age_s':0 for k in ['temp','stator','speed','ambient','aux']});a.append(r)
  return a
 seq=sequence();sf=StreamFeatures()
 for r in seq[:4]:v,status=sf.push(r)
 check('stream warmup and slope',status=='ok' and v['slope']==.1)
 _,s=sf.push(seq[3]);check('duplicate time rejected',s=='non_increasing_time')
 bad=dict(seq[4]);bad.pop('temp');_,s=sf.push(bad);check('missing input rejected',s=='insufficient_data')
 sf=StreamFeatures();bad=dict(seq[0]);bad['temp_age_s']=8;_,s=sf.push(bad);check('stale input rejected',s=='stale_or_future_input')
 sf=StreamFeatures();bad=dict(seq[0]);bad['temp_age_s']=-1;_,s=sf.push(bad);check('future input rejected',s=='stale_or_future_input')
 sf=StreamFeatures()
 for r in seq[:4]:v,s=sf.push(r)
 bad=dict(seq[4]);bad['time']+=pd.Timedelta(seconds=10);_,s=sf.push(bad);check('gap resets history',s=='warmup')
 sf=StreamFeatures()
 for r in seq[:4]:v,s=sf.push(r)
 bad=dict(seq[4]);bad['session_id']='new';_,s=sf.push(bad);check('session resets history',s=='warmup')
 altered=seq+[dict(seq[-1],time=seq[-1]['time']+pd.Timedelta(seconds=10),temp=999)]
 sf=StreamFeatures();out=[]
 for r in altered:
  v,s=sf.push(r)
  if v is not None:out.append(v['slope'])
 check('future perturbation cannot change issued feature',out[0]==.1)
 # Raw temporal alignment checked independently by searchsorted, including invalid selected events.
 for asset in VEH:
  raw=pd.read_parquet(ROOT/'data/raw'/f'{asset}.parquet');g=grid[grid.asset_id==asset].iloc[::max(1,int((grid.asset_id==asset).sum()/60))]
  for sid,(name,lo,hi,ttl) in CFG['signals'].items():
   d=raw[raw.value_id==int(sid)][['time','value']].sort_values('time');conf=d.groupby('time').value.nunique(dropna=False);bad=conf[conf>1].index;d=d.drop_duplicates('time',keep='last');d.loc[(~np.isfinite(d.value))|(d.value<lo)|(d.value>hi)|d.time.isin(bad),'value']=np.nan
   times=d.time.to_numpy();idx=np.searchsorted(times,g.time.to_numpy(),side='right')-1;valid=idx>=0;expected=np.full(len(g),np.nan)
   for k,j in enumerate(idx):
    if j>=0:
     age=(g.time.iloc[k]-d.time.iloc[j]).total_seconds()
     # Session boundary is enforced in grid builder; only compare nonmissing aligned values.
     if age<=ttl:expected[k]=d.value.iloc[j]
   mask=g[name].notna().to_numpy();check(asset+' independent asof '+name,np.allclose(g[name].to_numpy()[mask],expected[mask],atol=1e-12,equal_nan=True))
 summary=dict(events=n_events,sequential_feature_rows=len(stream),quality_rows=len(quality),full_stream_features_checked=True,single_record_model_checks_per_bundle=16)
 dump(OUT/'replay_summary.json',summary);return summary

def summarize(preds):
 selected=preds[preds.selected].copy();rows=[];regimes=[]
 for h,d in selected.groupby('horizon_s'):
  base=preds[(preds.horizon_s==h)&(preds.model=='persistence')]
  per=d.assign(err=(d.truth-d.prediction).abs()).groupby('asset_id').err.mean();bp=base.assign(err=(base.truth-base.prediction).abs()).groupby('asset_id').err.mean()
  rows.append(dict(horizon_s=int(h),n=len(d),vehicles=len(per),selected_pooled_mae_c=float((d.truth-d.prediction).abs().mean()),persistence_pooled_mae_c=float((base.truth-base.prediction).abs().mean()),selected_macro_vehicle_mae_c=float(per.mean()),persistence_macro_vehicle_mae_c=float(bp.mean()),relative_macro_improvement=float(1-per.mean()/bp.mean()),coverage=float(((d.truth>=d.lower)&(d.truth<=d.upper)).mean()),mean_interval_width_c=float((d.upper-d.lower).mean())))
  d=d.copy();d['speed_regime']=np.select([d.speed<2,d.speed<60],['stationary','below_60'],default='above_60');d['aux_regime']=np.where(d.aux>1000,'aux_above_1kW','aux_below_1kW')
  for field in ['speed_regime','aux_regime']:
   for label,s in d.groupby(field):regimes.append(dict(horizon_s=h,regime_type=field,regime=label,n=len(s),mae_c=float((s.truth-s.prediction).abs().mean()),coverage=float(((s.truth>=s.lower)&(s.truth<=s.upper)).mean())))
 pd.DataFrame(rows).to_csv(OUT/'summary.csv',index=False);pd.DataFrame(regimes).to_csv(OUT/'regime_metrics.csv',index=False)
 # Metrics are recalculated from serialized predictions in verify.py, not reused here.
 return rows

def main():
 OUT.mkdir(parents=True,exist_ok=True)
 import sys
 if '--resume-replay' in sys.argv:
  # Existing training outputs are immutable checkpoints; only replay/export is repeated.
  grid=pd.read_parquet(ROOT/'data/processed/thermal_grid_10s.parquet');d=pd.read_parquet(ROOT/'data/processed/samples.parquet');p=pd.read_parquet(OUT/'predictions.parquet');b=[joblib.load(f) for f in sorted((OUT/'models').glob('*.joblib'))]
  for m in json.loads((ROOT/'data/source_manifest.json').read_text()):check(m['asset_id']+' raw checkpoint hash',hashlib.sha256((ROOT/m['path']).read_bytes()).hexdigest()==m['sha256'])
  for name in ['temp','stator','speed','ambient','aux']:check('checkpoint no future '+name,((grid[name+'_source_time']<=grid.time)|grid[name+'_source_time'].isna()).all())
  for h in [10]+CFG['horizons_seconds']:
   sub=d[d.horizon_s==h];check('checkpoint horizon '+str(h),((sub.target_time-sub.time).dt.total_seconds()==h).all() and (sub.target_source_time>sub.time).all())
 else:
  grid=build_data();d=samples(grid);p,b=evaluate(d)
 replay=replay_and_checks(grid,d,p,b);summary=summarize(p)
 pd.DataFrame(CHECKS).to_csv(OUT/'checks.csv',index=False)
 dump(OUT/'execution_summary.json',dict(protocol_sha256=hashlib.sha256((ROOT/'protocol.json').read_bytes()).hexdigest(),checks=len(CHECKS),all_checks_passed=all(x['passed'] for x in CHECKS),summary=summary,replay=replay,versions=dict(python=platform.python_version(),pandas=pd.__version__,numpy=np.__version__,sklearn=sklearn.__version__)))
 print(pd.DataFrame(summary).to_string(index=False));print('CHECKS',len(CHECKS),flush=True)
if __name__=='__main__':main()
