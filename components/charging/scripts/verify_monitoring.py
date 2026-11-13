"""Independent serialized-metric checks and source-specific HealthCar export."""
from pathlib import Path
import json,hashlib
import pandas as pd,numpy as np,joblib
R=Path(__file__).resolve().parents[1];O=R/'results/monitoring';CHECKS=[]
def ck(name,v):
 CHECKS.append(dict(check=name,passed=bool(v)))
 if not v:raise AssertionError(name)
def q90(x):
 v=np.sort(np.asarray(x));return float(v[min(len(v),int(np.ceil((len(v)+1)*.9)))-1])
def main():
 p=pd.read_parquet(O/'predictions.parquet');m=pd.read_csv(O/'test_metrics.csv');v=pd.read_csv(O/'validation_comparison.csv')
 roles=json.loads((O/'roles_and_calibration.json').read_text());samples=pd.read_parquet(O/'samples.parquet');proto=json.loads((R/'monitoring_protocol.json').read_text())
 for row in m.itertuples():
  d=p[(p.fold==row.fold)&(p.model==row.model)];err=np.abs(d.truth-d.prediction)
  ck(f'fold {row.fold}/{row.model} metric recalculation',len(d)==row.n and np.isclose(err.mean(),row.mae_a,atol=1e-12) and np.isclose(err.groupby(d.trial_id).mean().mean(),row.macro_trial_mae_a,atol=1e-12))
  if row.selected:ck(f'fold {row.fold} interval coverage',np.isclose((np.abs(d.truth-d.prediction)<=(d.upper-d.lower)/2+1e-12).mean(),row.coverage,atol=1e-12))
 for role in roles:
  fold=role['fold'];scores=v[v.fold==fold].set_index('model').macro_trial_mae_a
  best=min(proto['candidates'],key=lambda n:scores[n]);chosen=best if scores[best]<=.95*scores['persistence'] else 'persistence'
  ck(f'fold {fold} validation-only selection',chosen==role['selected'])
  ss=[set(role[k]) for k in ['train_trials','selection_trials','calibration_trials','test_trials']]
  ck(f'fold {fold} disjoint trial roles',all(not(a&b) for i,a in enumerate(ss) for b in ss[i+1:]))
  b=joblib.load(O/'models'/f'fold{fold}.joblib');cal=samples[samples.fold==role['calibration_fold']]
  if chosen=='persistence':estimate=cal.current.to_numpy()
  elif chosen=='linear_trend':estimate=(cal.current+.1*cal.current_slope_05s).to_numpy()
  else:estimate=cal.current.to_numpy()+b['model'].predict(cal[proto['features']].to_numpy())
  ck(f'fold {fold} independent calibration quantile',np.isclose(q90(np.abs(estimate-cal.truth)),role['interval_q90_a'],atol=1e-12))
 s=json.loads((O/'summary.json').read_text());sel=p[p.selected];base=p[p.model=='persistence']
 e=(sel.truth-sel.prediction).abs();be=(base.truth-base.prediction).abs()
 ck('summary macro trials',np.isclose(e.groupby(sel.trial_id).mean().mean(),s['macro_trial_mae_a']))
 ck('summary baseline macro trials',np.isclose(be.groupby(base.trial_id).mean().mean(),s['persistence_macro_trial_mae_a']))
 ck('pooled and fold coverage agree',np.isclose(np.average(m[m.selected].coverage,weights=m[m.selected].n),s['coverage'],atol=1e-12))
 ck('one out-of-fold selected prediction per sample',not sel[['trial_id','time_s']].duplicated().any() and len(sel)==len(samples))
 ck('future target timestamps',(sel.target_source_s>sel.time_s).all() and np.allclose(sel.target_time_s-sel.time_s,.1,atol=1e-9))
 # Label integrity: compare serialized targets directly to future grid, not to the training output.
 grid=pd.read_parquet(R/'data/processed/charging_grid_100ms.parquet')
 joined=sel.merge(grid[['trial_id','time_s','current']].rename(columns={'time_s':'target_time_s','current':'observed_grid_current'}),on=['trial_id','target_time_s'],validate='many_to_one')
 ck('all serialized future observations match grid',len(joined)==len(sel) and np.allclose(joined.truth,joined.observed_grid_current,atol=1e-12))
 ep=pd.read_csv(O/'episodes.csv');openkeys={(r.trial_id,round(r.time_s,9)) for r in ep.itertuples()}
 # Independently replay the residual hysteresis across every selected test sample.
 rebuilt=[]
 for trial,d in sel.groupby('trial_id',sort=False):
  threshold=roles[int(d.fold.iloc[0])]['episode_threshold_a'];last=None;outside=inside=0;active=False
  for row in d.sort_values('time_s').itertuples():
   if last is None or abs((row.target_time_s-last)-.1)>1e-9:outside=inside=0;active=False
   if abs(row.truth-row.prediction)>threshold+1e-12:outside+=1;inside=0
   else:outside=0;inside+=1
   if outside>=3 and not active:rebuilt.append((trial,round(row.target_time_s,9)));active=True
   if active and inside>=2:active=False;outside=0
   last=row.target_time_s
 ck('independently rebuilt episode starts',set(rebuilt)==openkeys and len(rebuilt)==len(ep))
 quality=pd.read_csv(O/'input_quality.csv');meta=pd.read_csv(R/'results/frozen_condition_groups.csv').set_index('trial_id');issued=pd.read_parquet(O/'issued_expectations.parquet')
 ck('issued expectations independent of future observations',len(issued)==len(pd.read_parquet(O/'replay_features.parquet')) and not any(c in issued for c in ['truth','observed']))
 required=json.loads((R/'reference/healthcar_contract_keys.json').read_text())
 notifications=0;count=0;pending=0
 with (O/'healthcar_charging_results.jsonl').open('w',encoding='utf8',newline='\n') as writer:
  # Clock origin differs per recording; records are ordered inside their own source, never treated as a single physical EV.
  for trial,d in sel.groupby('trial_id',sort=True):
   expected=[];threshold=roles[int(d.fold.iloc[0])]['episode_threshold_a']
   for row in d.itertuples():
    notify=(trial,round(row.target_time_s,9)) in openkeys;review=abs(row.truth-row.prediction)>threshold+1e-12
    common=dict(asset_id='OSF94gkc_trial_'+trial,source_id='OSF94gkc:'+str(meta.loc[trial,'sha256']),asset_type='controlled_charging_test_recording',component='charging',time_basis='seconds_since_individual_recording_start',target='signed_battery_current',horizon_unit='seconds',unit='A',interval=dict(lower=float(row.lower),upper=float(row.upper),nominal=.9,interpretation='empirical residual interval; no guaranteed coverage'),data_quality='valid_released_file_snapshot',model=row.model,model_version='charging-monitor-v1',evidence_domain='controlled_PQ_charging_response_main_subset_no_physical_EV_holdout',fault_probability=None)
    a=dict(common,task='charging_current_response_expectation',as_of=float(row.time_s),horizon=.1,observed=None,estimate=float(row.prediction),review=False,notification=False,expected_snapshot_at=float(row.target_time_s),recommendation='Сохранить ожидаемый ток для последующей оценки отклонения; это не прогноз поломки.')
    b=dict(common,task='charging_current_response_monitoring',as_of=float(row.target_time_s),horizon=0,observed=float(row.truth),estimate=float(row.prediction),review=bool(review),notification=bool(notify),forecast_issued_at=float(row.time_s),recommendation='Устойчивое отклонение тока зарядки: проверить качество измерений, условия питания и ограничения зарядки. Причина неисправности не установлена.' if notify else ('Наблюдается отклонение тока; продолжить наблюдение.' if review else 'Нового уведомления нет; исправность оборудования этим не подтверждена.'))
    assert set(required).issubset(a) and set(required).issubset(b)
    assert a['observed'] is None
    expected.append(b);notifications+=notify;count+=1
   for row in issued[issued.trial_id==trial].itertuples():
    a=dict(asset_id='OSF94gkc_trial_'+trial,source_id='OSF94gkc:'+str(meta.loc[trial,'sha256']),asset_type='controlled_charging_test_recording',component='charging',task='charging_current_response_expectation',time_basis='seconds_since_individual_recording_start',as_of=float(row.time_s),target='signed_battery_current',horizon=.1,horizon_unit='seconds',observed=None,estimate=float(row.prediction),unit='A',interval=dict(lower=float(row.lower),upper=float(row.upper),nominal=.9,interpretation='empirical residual interval; numerical equality tolerance 1e-12 A; no coverage guarantee'),data_quality='valid_released_file_snapshot',model=row.model,model_version='charging-monitor-v1',review=False,notification=False,recommendation='Сохранить ожидаемый ток для последующей оценки отклонения; это не прогноз поломки.',evidence_domain='controlled_PQ_charging_response_main_subset_no_physical_EV_holdout',fault_probability=None,expected_snapshot_at=float(row.expected_snapshot_at))
    assert set(required).issubset(a);expected.append(a);count+=1
   for row in quality[quality.trial_id==trial].itertuples():
    a=dict(asset_id='OSF94gkc_trial_'+trial,source_id='OSF94gkc:'+str(meta.loc[trial,'sha256']),asset_type='controlled_charging_test_recording',component='charging',task='charging_current_response_monitoring',time_basis='seconds_since_individual_recording_start',as_of=float(row.time_s),target='signed_battery_current',horizon=0,horizon_unit='seconds',observed=None,estimate=None,unit='A',interval=None,data_quality=row.status,model=None,model_version='charging-monitor-v1',review=False,notification=False,recommendation='Недостаточно свежих данных или истории; результат модели недоступен.',evidence_domain='controlled_PQ_charging_response',fault_probability=None)
    assert set(required).issubset(a);expected.append(a);count+=1;pending+=1
   expected.sort(key=lambda x:(x['as_of'],x['task']))
   assert all(a['as_of']<=b['as_of'] for a,b in zip(expected,expected[1:]))
   for item in expected:writer.write(json.dumps(item,ensure_ascii=False,allow_nan=False)+'\n')
 ck('notifications equal episode log',notifications==len(ep))
 ck('all input quality included',pending==len(quality))
 ck('predictive maintenance remains untrained',proto['B_unplanned_interruption_forecast'].startswith('not trained'))
 pd.DataFrame(CHECKS).to_csv(O/'independent_checks.csv',index=False)
 out=dict(checks=len(CHECKS),all_passed=True,common_results=count,notifications=notifications,quality_results=pending,selected_test_predictions=len(sel),models_for_natural_failure=False)
 (O/'independent_verification.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
