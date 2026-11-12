"""Grouped held-out charging-current response experiment; no failure classifier."""
from pathlib import Path
import json,hashlib,platform
import pandas as pd,numpy as np,joblib,sklearn
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
R=Path(__file__).resolve().parents[1];O=R/'results/monitoring'
C=json.loads((R/'monitoring_protocol.json').read_text());F=C['features'];CHECKS=[]
def ck(name,value):
 CHECKS.append(dict(check=name,passed=bool(value)))
 if not value:raise AssertionError(name)
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False,default=str))
def load_data():
 manifest=R/'results/frozen_condition_groups.csv'
 ck('frozen roles hash',hashlib.sha256(manifest.read_bytes()).hexdigest()==C['roles_manifest_sha256'])
 meta=pd.read_csv(manifest)
 ck('whole condition groups',meta.groupby('condition_group').fold.nunique().eq(1).all())
 ck('no duplicate core sources',not meta.core_fingerprint.duplicated().any())
 g=pd.read_parquet(R/'data/processed/charging_grid_100ms.parquet')
 g=g[g.trial_id.isin(meta.trial_id)].sort_values(['trial_id','time_s']).copy()
 g=g.merge(meta[['trial_id','category','fold','event_start_s','duration_s','condition_group']],on='trial_id',validate='many_to_one')
 return g
def samples(g):
 d=g.sort_values(['trial_id','time_s']).copy();by=d.groupby('trial_id',sort=False)
 current_hist=np.column_stack([by.current.shift(k).to_numpy() for k in range(5,-1,-1)])
 voltage_hist=np.column_stack([by.voltage.shift(k).to_numpy() for k in range(5,-1,-1)])
 time_hist=by.time_s.shift(5)
 d['current_lag1']=by.current.shift(1);d['current_lag3']=by.current.shift(3);d['current_lag5']=by.current.shift(5)
 d['current_slope_05s']=(d.current-d.current_lag5)/.5
 d['current_std_06']=np.std(current_hist,axis=1)
 d['voltage_delta_05s']=d.voltage-by.voltage.shift(5)
 d['truth']=by.current.shift(-1);d['target_time_s']=by.time_s.shift(-1)
 d['target_source_s']=by.current_source_s.shift(-1)
 valid=np.isfinite(current_hist).all(axis=1)&np.isfinite(voltage_hist).all(axis=1)&np.isclose(d.time_s-time_hist,.5,atol=1e-9)
 valid &= d.truth.notna()&np.isclose(d.target_time_s-d.time_s,.1,atol=1e-9)
 d=d.loc[valid].copy();d['delta']=d.truth-d.current
 d['nominal_phase']=np.select([d.target_time_s<d.event_start_s,d.target_time_s<d.event_start_s+d.duration_s],['before_programmed_PQ','during_programmed_PQ'],default='after_programmed_PQ')
 ck('all future labels',d.target_source_s.gt(d.time_s).all())
 ck('finite causal features',np.isfinite(d[F].to_numpy()).all())
 d.to_parquet(O/'samples.parquet',index=False);return d
def predict(name,model,d):
 if name=='persistence':return d.current.to_numpy(float)
 if name=='linear_trend':return (d.current+.1*d.current_slope_05s).to_numpy(float)
 return d.current.to_numpy(float)+model.predict(d[F].to_numpy(float))
def macro(d,p):return float(pd.Series(np.abs(d.truth.to_numpy()-p),index=d.trial_id).groupby(level=0).mean().mean())
def quantile(a,q):return float(np.sort(a)[min(len(a),int(np.ceil((len(a)+1)*q)))-1])
def episodes(d,p,threshold):
 log=[];last=None;trial=None;streak=inside=0;active=False
 for row,estimate in zip(d.itertuples(),p):
  if row.trial_id!=trial or last is None or not np.isclose(row.target_time_s-last,.1,atol=1e-9):streak=inside=0;active=False
  out=abs(row.truth-estimate)>threshold+1e-12
  streak=streak+1 if out else 0;inside=0 if out else inside+1
  if not active and streak>=3:
   active=True;log.append(dict(trial_id=row.trial_id,time_s=row.target_time_s,residual_a=float(row.truth-estimate),threshold_a=threshold,nominal_phase=row.nominal_phase,reason='three_consecutive_current_response_residual_exceedances'))
  if active and inside>=2:active=False;streak=0
  trial=row.trial_id;last=row.target_time_s
 return log
def fit_evaluate(d):
 rows=[];val=[];preds=[];roles=[];logs=[]
 for fold in range(4):
  tr=d[d.fold==(fold+3)%4];va=d[d.fold==(fold+1)%4];ca=d[d.fold==(fold+2)%4];te=d[d.fold==fold]
  ck('fold '+str(fold)+' nonempty roles',min(len(tr),len(va),len(ca),len(te))>0)
  sets=[set(x.condition_group) for x in [tr,va,ca,te]]
  ck('fold '+str(fold)+' independent condition groups',all(not(a&b) for i,a in enumerate(sets) for b in sets[i+1:]))
  models={'persistence':None,'linear_trend':None,'ridge_delta':make_pipeline(StandardScaler(),Ridge(alpha=10)).fit(tr[F].to_numpy(float),tr.delta.to_numpy(float)),
   'random_forest_delta':RandomForestRegressor(n_estimators=100,min_samples_leaf=15,max_features=1.,random_state=2026,n_jobs=1).fit(tr[F].to_numpy(float),tr.delta.to_numpy(float))}
  scores={name:macro(va,predict(name,model,va)) for name,model in models.items()}
  best=min(scores,key=scores.get);selected=best if scores[best]<=.95*scores['persistence'] else 'persistence'
  for name,score in scores.items():val.append(dict(fold=fold,model=name,macro_trial_mae_a=score,selected=name==selected))
  cp=predict(selected,models[selected],ca);err=np.abs(cp-ca.truth.to_numpy());q=quantile(err,.9)
  for qt in C['episodes']['quantiles']:
   threshold=max(.2,quantile(err,qt));el=episodes(ca,cp,threshold);rate=len(el)/(len(ca)*.1/60)
   if rate<=1:break
  role=dict(fold=fold,train_fold=(fold+3)%4,selection_fold=(fold+1)%4,calibration_fold=(fold+2)%4,test_fold=fold,
   train_trials=sorted(tr.trial_id.unique()),selection_trials=sorted(va.trial_id.unique()),calibration_trials=sorted(ca.trial_id.unique()),test_trials=sorted(te.trial_id.unique()),
   selected=selected,interval_q90_a=q,episode_threshold_a=threshold,threshold_quantile=qt,calibration_episodes_per_evaluated_minute=rate)
  roles.append(role);(O/'models').mkdir(exist_ok=True)
  joblib.dump(dict(name=selected,model=models[selected],features=F,fold=fold,q90_a=q,threshold_a=threshold,protocol_sha256=hashlib.sha256((R/'monitoring_protocol.json').read_bytes()).hexdigest()),O/'models'/f'fold{fold}.joblib')
  for name,model in models.items():
   p=predict(name,model,te);z=te[['trial_id','time_s','target_time_s','target_source_s','category','nominal_phase','truth','fold']].copy()
   z['model']=name;z['prediction']=p;z['selected']=name==selected;z['lower']=p-q if name==selected else np.nan;z['upper']=p+q if name==selected else np.nan
   cov=float((np.abs(p-te.truth.to_numpy())<=q+1e-12).mean()) if name==selected else np.nan
   rows.append(dict(fold=fold,model=name,selected=name==selected,n=len(te),trials=te.trial_id.nunique(),mae_a=float(np.abs(p-te.truth.to_numpy()).mean()),macro_trial_mae_a=macro(te,p),coverage=cov,interval_width_a=2*q if name==selected else np.nan))
   preds.append(z)
   if name==selected:
    ll=episodes(te,p,threshold)
    for item in ll:item['fold']=fold
    logs.extend(ll)
  print('fold',fold,'selected',selected,'validation MAE',scores[selected],'calibration rate',rate,flush=True)
 p=pd.concat(preds,ignore_index=True);p.to_parquet(O/'predictions.parquet',index=False)
 pd.DataFrame(rows).to_csv(O/'test_metrics.csv',index=False);pd.DataFrame(val).to_csv(O/'validation_comparison.csv',index=False)
 pd.DataFrame(logs,columns=['trial_id','time_s','residual_a','threshold_a','nominal_phase','reason','fold']).to_csv(O/'episodes.csv',index=False);dump(O/'roles_and_calibration.json',roles)
 return p,roles
class StreamFeatures:
 def __init__(self):self.h=[];self.trial=None;self.last=None
 def push(self,row):
  trial=row['trial_id'];t=row['time_s']
  if trial!=self.trial:self.h=[];self.last=None;self.trial=trial
  if self.last is not None and t<=self.last:self.h=[];return None,'non_increasing_time'
  if self.last is not None and not np.isclose(t-self.last,.1,atol=1e-9):self.h=[]
  self.last=t
  for key in ['current','voltage']:
   if key not in row or not np.isfinite(row[key]):self.h=[];return None,'missing_input'
   age=row.get(key+'_age_s',np.nan)
   if not np.isfinite(age) or age<0 or age>.05:self.h=[];return None,'stale_or_future_input'
  self.h.append(dict(row));self.h=self.h[-6:]
  if len(self.h)<6:return None,'warmup'
  a=dict(row);h=self.h;a.update(current_lag1=h[-2]['current'],current_lag3=h[-4]['current'],current_lag5=h[0]['current'],current_slope_05s=(row['current']-h[0]['current'])/.5,current_std_06=float(np.std([x['current'] for x in h])),voltage_delta_05s=row['voltage']-h[0]['voltage'])
  return a,'ok'
def replay(g,d,p,roles):
 records=[];quality=[]
 for trial,sub in g.groupby('trial_id',sort=False):
  sf=StreamFeatures()
  for row in sub.sort_values('time_s').to_dict('records'):
   feature,status=sf.push(row)
   if feature is not None:records.append(feature)
   else:quality.append(dict(trial_id=trial,time_s=row['time_s'],status=status))
 stream=pd.DataFrame(records);stream.to_parquet(O/'replay_features.parquet',index=False);pd.DataFrame(quality).to_csv(O/'input_quality.csv',index=False)
 predictions=[];issued=[]
 for role in roles:
  fold=role['fold'];b=joblib.load(O/'models'/f'fold{fold}.joblib');te=d[d.fold==fold]
  pair=te[['trial_id','time_s']+F].merge(stream[['trial_id','time_s']+F],on=['trial_id','time_s'],suffixes=('_offline','_stream'),validate='one_to_one')
  ck('fold '+str(fold)+' all samples emitted',len(pair)==len(te))
  for f in F:ck('fold '+str(fold)+' feature '+f,np.allclose(pair[f+'_offline'],pair[f+'_stream'],atol=1e-12))
  s=te[['trial_id','time_s']].merge(stream,on=['trial_id','time_s'],validate='one_to_one')
  estimate=predict(b['name'],b['model'],s);reference=p[(p.fold==fold)&p.selected]
  ck('fold '+str(fold)+' all replay estimates',np.allclose(estimate,reference.prediction,atol=1e-12))
  idx=np.unique(np.linspace(0,len(s)-1,min(16,len(s))).astype(int));one=np.array([predict(b['name'],b['model'],s.iloc[[k]])[0] for k in idx])
  ck('fold '+str(fold)+' single-record predictions',np.allclose(one,estimate[idx],atol=1e-10))
  z=s[['trial_id','time_s']].copy();z['estimate']=estimate;predictions.append(z)
  all_s=stream[stream.fold==fold];all_p=predict(b['name'],b['model'],all_s)
  issued_part=all_s[['trial_id','time_s']].copy();issued_part['prediction']=all_p;issued_part['expected_snapshot_at']=np.round(issued_part.time_s+.1,9)
  issued_part['fold']=fold;issued_part['model']=b['name'];issued_part['lower']=all_p-b['q90_a'];issued_part['upper']=all_p+b['q90_a'];issued.append(issued_part)
 all_issued=pd.concat(issued,ignore_index=True);all_issued.to_parquet(O/'issued_expectations.parquet',index=False)
 ck('expectation issued for every valid sequential input',len(all_issued)==len(stream))
 # Adversarial input checks of the stateful feature path.
 seq=[dict(trial_id='unit',time_s=k/10,current=float(k),voltage=400.,current_age_s=0.,voltage_age_s=0.) for k in range(8)]
 sf=StreamFeatures()
 for row in seq[:6]:out,status=sf.push(row)
 ck('stream warmup arithmetic',status=='ok' and out['current_slope_05s']==10)
 _,status=sf.push(seq[5]);ck('duplicate time rejected',status=='non_increasing_time')
 for label,key,value in [('missing','current',None),('stale','current_age_s',.06),('future','voltage_age_s',-.01)]:
  sf=StreamFeatures();row=dict(seq[0]);row[key]=value if value is not None else np.nan
  out,status=sf.push(row);ck(label+' rejected',out is None and status!='ok')
 for key,value,label in [('time_s',1.,'time gap'),('trial_id','other','trial change')]:
  sf=StreamFeatures()
  for row in seq[:6]:sf.push(row)
  row=dict(seq[6]);row[key]=value;out,status=sf.push(row);ck(label+' resets history',out is None and status=='warmup')
 sf=StreamFeatures();first=[]
 for row in seq:
  out,status=sf.push(row)
  if out:first.append(out['current_slope_05s'])
 changed=[dict(x) for x in seq];changed[-1]['current']=999.;sf=StreamFeatures();second=[]
 for row in changed:
  out,status=sf.push(row)
  if out:second.append(out['current_slope_05s'])
 ck('future perturbation preserves earlier outputs',first[:-1]==second[:-1])
 return dict(sequential_feature_rows=len(stream),quality_rows=len(quality),expectations_without_future_observation=len(stream)-len(d),complete_sample_predictions_checked=len(d),single_record_predictions_checked=64,model_comparison='complete vectorized model calls on sequential features plus 64 single-record calls')
def summarize(p):
 sel=p[p.selected];base=p[p.model=='persistence'];m=(sel.truth-sel.prediction).abs().groupby(sel.trial_id).mean();b=(base.truth-base.prediction).abs().groupby(base.trial_id).mean()
 summary=dict(n=len(sel),trials=sel.trial_id.nunique(),macro_trial_mae_a=float(m.mean()),persistence_macro_trial_mae_a=float(b.mean()),relative_improvement=float(1-m.mean()/b.mean()),pooled_mae_a=float((sel.truth-sel.prediction).abs().mean()),coverage=float((np.abs(sel.truth-sel.prediction)<=(sel.upper-sel.lower)/2+1e-12).mean()),mean_interval_width_a=float((sel.upper-sel.lower).mean()))
 dump(O/'summary.json',summary)
 regime=[]
 for field in ['category','nominal_phase']:
  for label,sub in sel.groupby(field):regime.append(dict(regime_type=field,regime=label,n=len(sub),trials=sub.trial_id.nunique(),mae_a=float((sub.truth-sub.prediction).abs().mean()),coverage=float((np.abs(sub.truth-sub.prediction)<=(sub.upper-sub.lower)/2+1e-12).mean())))
 pd.DataFrame(regime).to_csv(O/'regime_metrics.csv',index=False);return summary
def main():
 O.mkdir(parents=True,exist_ok=True)
 g=load_data()
 if '--resume-replay' in __import__('sys').argv:
  d=pd.read_parquet(O/'samples.parquet');p=pd.read_parquet(O/'predictions.parquet');roles=json.loads((O/'roles_and_calibration.json').read_text())
 else:d=samples(g);p,roles=fit_evaluate(d)
 # Numeric boundary comparisons are identical in serialized and summary metrics.
 metrics=pd.read_csv(O/'test_metrics.csv');logs=[]
 for role in roles:
  z=p[(p.fold==role['fold'])&p.selected]
  coverage=float((np.abs(z.truth-z.prediction)<=role['interval_q90_a']+1e-12).mean())
  metrics.loc[(metrics.fold==role['fold'])&metrics.selected,'coverage']=coverage
  logs.extend([dict(x,fold=role['fold']) for x in episodes(d[d.fold==role['fold']],z.prediction.to_numpy(),role['episode_threshold_a'])])
  ca=d[d.fold==role['calibration_fold']];bundle=joblib.load(O/'models'/f'fold{role["fold"]}.joblib');cp=predict(bundle['name'],bundle['model'],ca)
  role['calibration_episodes_per_evaluated_minute']=len(episodes(ca,cp,role['episode_threshold_a']))/(len(ca)*.1/60)
  ck('frozen calibration budget fold '+str(role['fold']),role['calibration_episodes_per_evaluated_minute']<=1)
 metrics.to_csv(O/'test_metrics.csv',index=False);pd.DataFrame(logs,columns=['trial_id','time_s','residual_a','threshold_a','nominal_phase','reason','fold']).to_csv(O/'episodes.csv',index=False);dump(O/'roles_and_calibration.json',roles)
 r=replay(g,d,p,roles);s=summarize(p)
 pd.DataFrame(CHECKS).to_csv(O/'execution_checks.csv',index=False)
 dump(O/'execution_summary.json',dict(checks=len(CHECKS),all_passed=all(x['passed'] for x in CHECKS),replay=r,results=s,versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__)))
 print(json.dumps(s,indent=2));print('checks',len(CHECKS))
if __name__=='__main__':main()
