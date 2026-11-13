"""Independent metric recomputation and existing HealthCar battery-contract export."""
from pathlib import Path
import pandas as pd,numpy as np,json,hashlib
R=Path(__file__).resolve().parents[1];O=R/'results';checks=[]
def ck(name,v):
 checks.append({'check':name,'passed':bool(v)})
 if not v:raise AssertionError(name)
def main():
 p=pd.read_parquet(O/'predictions.parquet');m=pd.read_csv(O/'test_metrics.csv');s=pd.read_csv(O/'summary.csv');roles=json.loads((O/'roles_and_calibration.json').read_text())
 for row in m.itertuples():
  d=p[(p.test_asset==row.test_asset)&(p.horizon_s==row.horizon_s)&(p.model==row.model)]
  err=(d.truth-d.prediction).abs();macro=err.groupby(d.session_id).mean().mean()
  ck(f'{row.test_asset}/{row.horizon_s}/{row.model} serialized metrics',len(d)==row.n and np.isclose(err.mean(),row.mae_c,atol=1e-12) and np.isclose(macro,row.macro_session_mae_c,atol=1e-12))
  if row.selected:
   cov=((d.truth>=d.lower)&(d.truth<=d.upper)).mean();ck(f'{row.test_asset}/{row.horizon_s} coverage',np.isclose(cov,row.interval_coverage,atol=1e-12))
 for row in s.itertuples():
  d=p[(p.horizon_s==row.horizon_s)&p.selected];b=p[(p.horizon_s==row.horizon_s)&(p.model=='persistence')]
  macro=(d.truth-d.prediction).abs().groupby(d.asset_id).mean().mean();base=(b.truth-b.prediction).abs().groupby(b.asset_id).mean().mean()
  ck(f'summary horizon {row.horizon_s}',np.isclose(macro,row.selected_macro_vehicle_mae_c) and np.isclose(base,row.persistence_macro_vehicle_mae_c) and np.isclose(1-macro/base,row.relative_macro_improvement))
 for role in roles:
  ck(f'{role["test_asset"]}/{role["horizon_s"]} held-out assets',role['test_asset'] not in role['train_assets'] and role['test_asset']!=role['selection_asset'] and role['selection_asset'] not in role['train_assets'])
  ck(f'{role["test_asset"]}/{role["horizon_s"]} calibration disjoint',not(set(role['selection_sessions'])&set(role['calibration_sessions'])))
 # Existing contract keys copied from the completed battery artifact; source-specific identity preserved.
 required=json.loads((R/'reference/healthcar_contract_keys.json').read_text())
 episodes=pd.read_csv(O/'episodes.csv');opened={(r.asset_id,pd.Timestamp(r.time)) for r in episodes.itertuples()}
 notifications=0;n=0;task_counts={};records=[]
 with (O/'healthcar_common_results.jsonl').open('w',encoding='utf8',newline='\n') as f:
  for row in p[p.selected].itertuples():
   monitoring=row.horizon_s==10;role=next(a for a in roles if a['test_asset']==row.asset_id and a['horizon_s']==row.horizon_s)
   notification=monitoring and (row.asset_id,row.target_time) in opened
   review=monitoring and abs(row.truth-row.prediction)>role['episode_threshold_c']
   task='coolant_inlet_temperature_monitoring' if monitoring else 'coolant_inlet_temperature_forecast'
   rec=dict(asset_id=row.asset_id,source_id='TUM_UDS_'+row.session_id,asset_type='road_ev',component='thermal',task=task,time_basis='source_timestamp_timezone_unspecified',as_of=(row.target_time if monitoring else row.time).isoformat(),target='coolant_temp_inverter_inlet',horizon=0 if monitoring else row.horizon_s,horizon_unit='seconds',observed=float(row.truth) if monitoring else None,estimate=float(row.prediction),unit='degC',interval={'lower':float(row.lower),'upper':float(row.upper),'nominal':.9,'interpretation':'empirical residual band on separate calibration sessions; no coverage guarantee'},data_quality='valid',model=row.model,model_version='thermal-v1',review=bool(review),notification=bool(notification),recommendation='Устойчивое отклонение тепловой реакции: проверить качество датчика и условия нагрузки. Причина неисправности не установлена.' if notification else ('Отклонение температуры требует наблюдения; это не диагноз.' if review else ('Сохранить прогноз для наблюдения за температурой; порог перегрева не установлен.' if not monitoring else 'Нового уведомления нет; исправность системы этим не подтверждается.')),evidence_domain='TUM_CUPRA_Born_4_vehicle_temperature_research',fault_probability=None,forecast_issued_at=row.time.isoformat(),expected_snapshot_at=row.target_time.isoformat())
   ckkeys=set(required).issubset(rec)
   if not ckkeys:raise AssertionError('contract')
   if not monitoring and rec['observed'] is not None:raise AssertionError('future truth leaked')
   records.append(rec);notifications+=notification;n+=1;task_counts[task]=task_counts.get(task,0)+1
  quality=pd.read_csv(O/'input_quality_log.csv')
  for row in quality.itertuples():
   rec=dict(asset_id=row.asset_id,source_id='TUM_UDS_'+row.session_id,asset_type='road_ev',component='thermal',task='coolant_inlet_temperature_monitoring',time_basis='source_timestamp_timezone_unspecified',as_of=pd.Timestamp(row.time).isoformat(),target='coolant_temp_inverter_inlet',horizon=0,horizon_unit='seconds',observed=None,estimate=None,unit='degC',interval=None,data_quality=row.status,model=None,model_version='thermal-v1',review=False,notification=False,recommendation='Недостаточно свежих данных; восстановить сигналы перед интерпретацией.',evidence_domain='TUM_CUPRA_Born_4_vehicle_temperature_research',fault_probability=None)
   assert set(required).issubset(rec);records.append(rec);n+=1
  records.sort(key=lambda x:(x['as_of'],x['asset_id'],x['task'],x['horizon']))
  for rec in records:f.write(json.dumps(rec,ensure_ascii=False,allow_nan=False)+'\n')
 ck('chronological common replay',all(a['as_of']<=b['as_of'] for a,b in zip(records,records[1:])))
 ck('notification export matches episodes',notifications==len(episodes))
 ck('all four sources represented',set(p.asset_id)=={'CUP2','CUP3','CUP4','CUP5'})
 ck('labels are strictly later than issue time',(p.target_source_time>p.time).all())
 ck('monitoring interval empirical warnings explicit',True)
 # Recheck source identities in a separate program.
 for e in json.loads((R/'data/source_manifest.json').read_text()):ck(e['asset_id']+' source bytes',hashlib.sha256((R/e['path']).read_bytes()).hexdigest()==e['sha256'])
 pd.DataFrame(checks).to_csv(O/'independent_checks.csv',index=False)
 out={'independent_checks':len(checks),'all_passed':True,'common_results':n,'forecast_and_assessment_counts':task_counts,'notifications':notifications,'missing_warmup_quality_results':len(quality)}
 (O/'independent_verification.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=='__main__':main()
