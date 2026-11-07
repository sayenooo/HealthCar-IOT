"""Battery subplan execution: primary-source voltage screening + separate lab SOH research.

Run: python scripts/run_battery.py
No web access is needed after scripts/fetch_sources.py has verified the inputs.
"""
from pathlib import Path
import sys,json,hashlib,time,platform
from dataclasses import dataclass
import numpy as np
import pandas as pd
import sklearn,joblib
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
# The six laboratory modules are shared with the root research pipeline.
# Their former component copies were byte-identical at the cleanup checkpoint.
sys.path.insert(0,str(ROOT.parents[1]/'src'))
from healthcar.cross_cell_soh import evaluate_unseen_cells
from healthcar.external_calce import evaluate_external,nasa_source_models
from healthcar.forecasting import FEATURES,load_cells,make_samples
from healthcar.cross_cell_soh import predict as soh_predict,fit as soh_fit
from healthcar.soh_threshold_events import run_threshold_study
from fetch_sources import BMW

OUT=ROOT/'results'; OUT.mkdir(exist_ok=True)
COLS={'Time [s]':'source_time_s','Velocity [km/h]':'speed_kmh',
      'Battery Voltage [V]':'voltage_v','Battery Current [A]':'current_a',
      'Battery Temperature [°C]':'battery_temp_c','SoC [%]':'soc_pct',
      'Longitudinal Acceleration [m/s^2]':'accel_mps2','Ambient Temperature [°C]':'ambient_temp_c'}
INPUTS=['current_a','soc_pct','battery_temp_c','ambient_temp_c','speed_kmh','accel_mps2']
ALL=INPUTS+['voltage_v']

def dump(path,x):path.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False,default=str),encoding='utf8')
def gitblob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()

def load_bmw(*, write_outputs=True):
    windows=[];audit=[]
    for trip,(sha,expected) in BMW.items():
        path=ROOT/'data/raw'/f'{trip}.csv';b=path.read_bytes()
        assert gitblob(b)==sha,trip+' source identity changed'
        d=pd.read_csv(path,sep=';',encoding='latin1')
        assert len(d)==expected and set(COLS).issubset(d),trip+' schema/rows'
        r=d[list(COLS)].rename(columns=COLS).apply(pd.to_numeric,errors='raise')
        assert np.isfinite(r.to_numpy()).all(),trip+' missing/nonfinite required signals'
        assert r.source_time_s.is_unique and np.allclose(np.diff(r.source_time_s),.1,atol=1e-6),trip+' sampling'
        assert r.source_time_s.iloc[0]==0
        # Completed 10 s windows only; available after the last raw sample in the window.
        r['bin']=np.floor((r.source_time_s+1e-6)/10).astype(int)
        counts=r.groupby('bin').size()
        g=r.groupby('bin')[ALL].mean()
        g['sample_count']=counts;g['available_time_s']=r.groupby('bin').source_time_s.max()
        g=g[g.sample_count==100].copy()
        g['bin']=g.index;g['window_end_s']=10*(g['bin']+1)
        g['trip_id']=trip
        # Identity is source scoped: trips are not asserted to be independent cars.
        g['asset_id']='BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID'
        g['previous_voltage_v']=g.voltage_v.shift(1)
        g['regime']=np.select([g.speed_kmh<2,g.speed_kmh<60],['stationary','urban'],default='fast')
        windows.append(g.reset_index(drop=True))
        audit.append(dict(trip_id=trip,source_rows=len(d),complete_windows=len(g),
                          discarded_partial_rows=int(len(r)-g.sample_count.sum()),
                          duplicate_timestamps=int(r.source_time_s.duplicated().sum()),
                          missing_required_values=int(r.isna().sum().sum()),
                          sampling_s=.1,source_git_blob_sha=sha,encoding='latin1',
                          voltage_min_v=float(r.voltage_v.min()),voltage_max_v=float(r.voltage_v.max()),
                          current_min_a=float(r.current_a.min()),current_max_a=float(r.current_a.max()),
                          soc_min_pct=float(r.soc_pct.min()),soc_max_pct=float(r.soc_pct.max()),
                          temperature_min_c=float(r.battery_temp_c.min()),temperature_max_c=float(r.battery_temp_c.max())))
    frame=pd.concat(windows,ignore_index=True)
    if write_outputs:
        frame.to_csv(ROOT/'data/processed/bmw_battery_10s.csv',index=False)
        pd.DataFrame(audit).to_csv(OUT/'bmw_primary_data_audit.csv',index=False)
    return frame,audit

def models():
    return {'median':None,'persistence':None,
            'electrical_ridge':make_pipeline(StandardScaler(),Ridge(alpha=10)),
            'context_ridge':make_pipeline(StandardScaler(),Ridge(alpha=10)),
            'random_forest':RandomForestRegressor(n_estimators=120,min_samples_leaf=4,max_features=1.,random_state=2026,n_jobs=1)}
def cols(name):return ['current_a','soc_pct'] if name=='electrical_ridge' else INPUTS
def fit_model(name,model,d):
    if model is not None:model.fit(d[cols(name)],d.voltage_v)
    return {'name':name,'model':model,'median':float(d.voltage_v.median())}
def estimate(bundle,d):
    name=bundle['name']
    if name=='median':return np.full(len(d),bundle['median'])
    if name=='persistence':return d.previous_voltage_v.to_numpy(float)
    return bundle['model'].predict(d[cols(name)])

@dataclass
class StreamMonitor:
    bundle:dict
    thresholds:dict
    previous:float|None=None
    last_time:float|None=None
    streak:int=0
    last_notice:float=-1e30
    def step(self,row):
        try:
            raw_time=row['window_end_s']
            t=float(raw_time)
            if isinstance(raw_time,(bool,np.bool_)) or not np.isfinite(t):
                raise ValueError('Invalid observation time')
        except (KeyError,TypeError,ValueError,OverflowError):
            self.previous=None;self.streak=0
            return dict(status='insufficient_data',notification=False,review=False)
        if self.last_time is not None and t<=self.last_time:raise ValueError('Non-increasing observation time')
        if self.last_time is not None and t-self.last_time>10.001:
            self.previous=None;self.streak=0
        self.last_time=t
        try:
            x=np.array([row.get(k,np.nan) for k in ALL],float)
        except (TypeError,ValueError,OverflowError):
            self.previous=None;self.streak=0
            return dict(status='insufficient_data',notification=False,review=False)
        if not np.isfinite(x).all():
            self.previous=None;self.streak=0
            return dict(status='insufficient_data',notification=False,review=False)
        if not (0<=row['soc_pct']<=100 and row['voltage_v']>0 and row['speed_kmh']>=-.5):
            self.previous=None;self.streak=0
            return dict(status='invalid_data',notification=False,review=False)
        if self.previous is None:
            self.previous=float(row['voltage_v'])
            return dict(status='warmup',notification=False,review=False)
        frame=pd.DataFrame([{**row,'previous_voltage_v':self.previous}])
        yhat=float(estimate(self.bundle,frame)[0]);self.previous=float(row['voltage_v'])
        regime='stationary' if row['speed_kmh']<2 else 'urban' if row['speed_kmh']<60 else 'fast'
        threshold=self.thresholds.get(regime,self.thresholds['global'])
        residual=abs(float(row['voltage_v'])-yhat);flag=bool(residual>threshold)
        self.streak=self.streak+1 if flag else 0
        notify=bool(flag and self.streak>=2 and t-self.last_notice>=60)
        if notify:self.last_notice=t
        msg=('Observed voltage differs persistently from the calibrated expectation. Review the operating context and repeat measurements; this result does not diagnose a fault.' if notify else 'No new review notification; this does not establish battery health.')
        return dict(status='scored',expected_voltage_v=yhat,residual_v=residual,threshold_v=float(threshold),review=flag,notification=notify,recommendation=msg)

def run_monitoring(frame):
    (OUT/'models').mkdir(exist_ok=True)
    ids=sorted(frame.trip_id.unique());metrics=[];comparisons=[];replay_rows=[];roles=[];tests=[]
    protocol={'target':'mean pack voltage in a completed 10-second window; concurrent monitoring, not future forecasting',
      'features':INPUTS,'excluded_features':['current voltage target','power derived using voltage','future measurements'],
      'selection':'5 whole fit trips -> 1 separate tuning trip; refit winner on fit+tuning; separate whole calibration trip; heldout whole test trip',
      'candidate_order':['median','persistence','electrical_ridge','context_ridge','random_forest'],
      'threshold':'97.5% calibration residual quantile; regime-specific only with >=12 calibration rows; otherwise global',
      'notifications':'2 consecutive flagged completed windows; 60-second cooldown; reset on data gap or invalid row',
      'acceptance':'complete comparison including baselines; preserve selected baseline if it wins; describe alert burden and transfer failures without retuning test',
      'fault_labels':False,'test_context':'historical previously studied trips; new voltage target, exploratory retrospective evaluation; not prospective validation'}
    dump(OUT/'monitoring_protocol.json',protocol)
    for held in ids:
        other=[i for i in ids if i!=held];cal_id=other[-1];tune_id=other[-2];fit_ids=other[:-2]
        usable=frame[frame.previous_voltage_v.notna()]
        train=usable[usable.trip_id.isin(fit_ids)].copy();tune=usable[usable.trip_id==tune_id].copy()
        cal=usable[usable.trip_id==cal_id].copy();test=usable[usable.trip_id==held].copy()
        assert set(fit_ids).isdisjoint([tune_id,cal_id,held]) and len({tune_id,cal_id,held})==3
        candidates=models();bundles={k:fit_model(k,m,train) for k,m in candidates.items()}
        tune_mae={k:float(mean_absolute_error(tune.voltage_v,estimate(v,tune))) for k,v in bundles.items()}
        # Deterministic simplicity preference; the test never participates in selection.
        order=protocol['candidate_order'];winner=min(order,key=lambda k:(tune_mae[k],order.index(k)))
        refit=pd.concat([train,tune]);final={k:fit_model(k,m,refit) for k,m in models().items()}
        selected=final[winner]
        rc=np.abs(cal.voltage_v.to_numpy()-estimate(selected,cal))
        thresholds={'global':float(np.quantile(rc,.975))}
        for regime in ['stationary','urban','fast']:
            arr=rc[cal.regime.to_numpy()==regime]
            thresholds[regime]=float(np.quantile(arr,.975)) if len(arr)>=12 else thresholds['global']
        joblib.dump(dict(bundle=selected,thresholds=thresholds),OUT/'models'/f'{held}.joblib')
        for name,bundle in final.items():
            comparisons.append(dict(test_trip=held,model=name,tune_mae_v=tune_mae[name],test_mae_v=float(mean_absolute_error(test.voltage_v,estimate(bundle,test))),selected=name==winner))
        full=frame[frame.trip_id==held].copy();stream=StreamMonitor(selected,thresholds);items=[]
        for row in full.to_dict('records'):
            started=time.perf_counter()
            answer=stream.step(row)
            elapsed_ms=1000*(time.perf_counter()-started)
            items.append({**{k:row[k] for k in ['trip_id','asset_id','window_end_s','voltage_v','current_a','soc_pct','battery_temp_c','ambient_temp_c','speed_kmh','regime']},**answer,'inference_ms':elapsed_ms,'component':'battery','task':'voltage_monitoring','model':winner,'model_version':'battery_execution_v1'})
        rd=pd.DataFrame(items);scored=rd[rd.status=='scored']
        expected=estimate(selected,test)
        assert np.allclose(scored.expected_voltage_v,expected,rtol=0,atol=1e-9)
        cut=len(full)//2;prefix_stream=StreamMonitor(selected,thresholds)
        prefix=[prefix_stream.step(r) for r in full.iloc[:cut].to_dict('records')]
        # Compare an independent prefix execution with the corresponding full execution.
        for i,result in enumerate(prefix):
            assert result['status']==items[i]['status'] and result['notification']==items[i]['notification']
            if result['status']=='scored':assert abs(result['expected_voltage_v']-items[i]['expected_voltage_v'])<1e-9
        tests.extend([dict(check='batch_equals_replay',fold=held,passed=True),dict(check='prefix_invariance',fold=held,passed=True),dict(check='disjoint_trip_roles',fold=held,passed=True)])
        # Engineering checks on a copy: never included in field metrics.
        probe=StreamMonitor(selected,thresholds);bad=full.iloc[0].to_dict();bad['current_a']=np.nan
        assert probe.step(bad)['status']=='insufficient_data'
        second=full.iloc[1].to_dict();assert probe.step(second)['status']=='warmup'
        try:probe.step(second);raise AssertionError('Duplicate timestamp accepted')
        except ValueError:pass
        third=full.iloc[3].to_dict();assert probe.step(third)['status']=='warmup'
        invalid=full.iloc[4].to_dict();invalid['soc_pct']=120
        assert probe.step(invalid)['status']=='invalid_data'
        tests.append(dict(check='missing_duplicate_gap_invalid_input',fold=held,passed=True))
        flags=scored.review.to_numpy(bool);episodes=int(np.sum(flags & ~np.r_[False,flags[:-1]]))
        err=scored.residual_v.to_numpy(float)
        thresholds_test=scored.threshold_v.to_numpy(float)
        metrics.append(dict(test_trip=held,selected_model=winner,test_n=len(scored),mae_v=float(err.mean()),rmse_v=float(np.sqrt(np.mean(err**2))),
            median_baseline_mae_v=float(mean_absolute_error(test.voltage_v,estimate(final['median'],test))),
            persistence_mae_v=float(mean_absolute_error(test.voltage_v,estimate(final['persistence'],test))),
            electrical_ridge_mae_v=float(mean_absolute_error(test.voltage_v,estimate(final['electrical_ridge'],test))),
            review_windows=int(flags.sum()),review_episodes=episodes,notifications=int(scored.notification.sum()),
            scored_hours=len(scored)*10/3600,empirical_interval_coverage=float(np.mean(err<=thresholds_test)),
            mean_interval_width_v=float(2*thresholds_test.mean()),global_threshold_v=thresholds['global']))
        roles.append(dict(heldout_trip=held,fit_trips=fit_ids,tuning_trip=tune_id,calibration_trip=cal_id,refit_trips=fit_ids+[tune_id],selected_model=winner))
        replay_rows.extend(items)
        print('Monitoring fold',held,winner,'MAE',round(err.mean(),3),flush=True)
    md=pd.DataFrame(metrics);co=pd.DataFrame(comparisons);replay=pd.DataFrame(replay_rows)
    md.to_csv(OUT/'monitoring_by_trip.csv',index=False);co.to_csv(OUT/'monitoring_model_comparison.csv',index=False)
    replay.to_csv(OUT/'battery_monitoring_replay.csv',index=False)
    scored=replay[replay.status=='scored']
    scored.groupby('regime').agg(n=('residual_v','size'),mae_v=('residual_v','mean'),review_windows=('review','sum'),notifications=('notification','sum')).to_csv(OUT/'monitoring_by_regime.csv')
    tests=pd.DataFrame(tests);tests.to_csv(OUT/'monitoring_checks.csv',index=False);dump(OUT/'monitoring_roles.json',roles)
    result=dict(trips=len(ids),scored_windows=len(scored),mae_v=float(scored.residual_v.mean()),
        median_mae_v=float(np.average(md.median_baseline_mae_v,weights=md.test_n)),
        persistence_mae_v=float(np.average(md.persistence_mae_v,weights=md.test_n)),
        electrical_ridge_mae_v=float(np.average(md.electrical_ridge_mae_v,weights=md.test_n)),
        review_windows=int(md.review_windows.sum()),review_episodes=int(md.review_episodes.sum()),
        notifications=int(md.notifications.sum()),scored_hours=float(md.scored_hours.sum()),
        empirical_interval_coverage=float(np.average(md.empirical_interval_coverage,weights=md.test_n)),
        mean_interval_width_v=float(np.average(md.mean_interval_width_v,weights=md.test_n)),
        checks_passed=int(tests.passed.sum()),checks_total=len(tests))
    result['inference_p95_ms']=float(scored.inference_ms.quantile(.95))
    result['notifications_per_scored_hour']=result['notifications']/result['scored_hours']
    dump(OUT/'monitoring_summary.json',result)
    fig,axes=plt.subplots(4,2,figsize=(11,11))
    for ax,(trip,g) in zip(axes.ravel(),scored.groupby('trip_id',sort=True)):
        ax.plot(g.window_end_s/60,g.voltage_v,lw=1,label='Measured')
        ax.plot(g.window_end_s/60,g.expected_voltage_v,lw=1,label='Expected')
        flag=g[g.review];ax.scatter(flag.window_end_s/60,flag.voltage_v,s=12,c='#bd5439',label='Review')
        ax.set_title(trip);ax.set_xlabel('Completed trip minutes');ax.set_ylabel('Pack voltage (V)');ax.grid(alpha=.2)
    axes[0,0].legend(fontsize=7);fig.tight_layout();fig.savefig(OUT/'monitoring_voltage.png',dpi=150);plt.close(fig)
    return result

def online_features(history):
    if len(history)<6:return None
    # History contains observed capacity only, not future labels.
    cap=np.array([x[1] for x in history],float);s=cap/cap[0]
    return dict(soh_now=s[-1],soh_lag_1=s[-2],soh_lag_3=s[-4],change_1=s[-1]-s[-2],
        trailing_slope_5=(s[-1]-s[-6])/5,trailing_std_5=float(np.std(s[-6:],ddof=1)),cycle_idx=history[-1][0])

def lab_replay(nasa_csv,nasa):
    cells=load_cells(nasa_csv)
    # Reconstruct each OUTER fold, preserving the test cell's exclusion from fit,
    # tuning and interval calibration. Inputs are built from observed prefixes.
    rows=[];checks=[];params={}
    for role in nasa['protocol']['outer_roles']:
        cell=role['heldout_cell'];h=role['horizon']
        met=nasa['metrics'].query('heldout_cell == @cell and horizon == @h').iloc[0]
        cal=nasa['calibration'].query('heldout_cell == @cell and horizon == @h').iloc[0]
        data=make_samples(cells,h)
        params[(cell,h)]={'selected_model':met.selected_model,'fitted_model':soh_fit(met.selected_model,data[data.battery_id.isin(role['fit_ids'])]),'source_radius_pp':float(cal.model_radius_pp)}
    for cell,g in cells.groupby('battery_id',sort=True):
        history=[]
        for r in g.itertuples(index=False):
            history.append((int(r.discharge_index),float(r.capacity_ah)))
            features=online_features(history)
            if features is None:continue
            x=pd.DataFrame([{**features,'discharge_index':int(r.discharge_index)}])
            for horizon in (1,5,10):
                p=params[(cell,horizon)]
                x['horizon']=horizon
                pred=float(100*soh_predict(p['selected_model'],p['fitted_model'],x)[0])
                lower=pred-p['source_radius_pp'];upper=pred+p['source_radius_pp']
                current=features['soh_now']*100
                if current>80 and pred<=80:message='Projected crossing of illustrative 80% laboratory capacity reference; review the next measured capacity. This is not a replacement threshold.'
                elif current<=80:message='Measured laboratory capacity is below the illustrative research reference; no vehicle repair decision is inferred.'
                else:message='Laboratory capacity forecast available; continue measurements. No vehicle-specific conclusion.'
                rows.append(dict(asset_id='NASA_LAB_'+cell,component='battery',task='lab_soh_forecast',origin_cycle=int(r.discharge_index),horizon_cycles=horizon,forecast_soh_pct=pred,lower_pct=lower,upper_pct=upper,measured_soh_pct=current,model=p['selected_model'],recommendation=message))
        # Online prefix features must match offline features used in training.
        offline=make_samples(g,1).set_index('discharge_index')
        for origin in offline.index:
            prefix=[x for x in history if x[0]<=origin]
            actual=online_features(prefix)
            assert np.allclose([actual[k] for k in FEATURES],offline.loc[origin,FEATURES].to_numpy(float),atol=1e-10)
        checks.append(dict(check='lab_prefix_features_match_offline',asset=cell,passed=True))
    replay=pd.DataFrame(rows)
    frozen=nasa['predictions'].copy();frozen['asset_id']='NASA_LAB_'+frozen.heldout_cell
    joined=replay.merge(frozen,left_on=['asset_id','origin_cycle','horizon_cycles'],right_on=['asset_id','origin_cycle','horizon'])
    assert len(joined)==len(frozen)
    assert np.allclose(joined.forecast_soh_pct,joined.selected_pred_soh_pct,atol=1e-8,rtol=0)
    checks.append(dict(check='lab_heldout_predictions_equal_prefix_replay',asset='all',passed=True))
    assert set(replay.asset_id).isdisjoint({'BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID'})
    checks.append(dict(check='laboratory_and_road_assets_stay_separate',asset='all',passed=True))
    replay.to_csv(OUT/'laboratory_capacity_replay.csv',index=False)
    pd.DataFrame(checks).to_csv(OUT/'lab_replay_checks.csv',index=False)
    return len(rows),checks

def export_common_contract():
    road=pd.read_csv(OUT/'battery_monitoring_replay.csv')
    lab=pd.read_csv(OUT/'laboratory_capacity_replay.csv')
    events=[]
    for r in road.itertuples(index=False):
        ok=r.status=='scored'
        events.append(dict(asset_id=r.asset_id,source_id='BMW_PRIMARY_'+r.trip_id,asset_type='road_ev',
            component='battery',task='voltage_monitoring',time_basis='trip_elapsed_seconds',as_of=float(r.window_end_s),
            target='mean_pack_voltage_completed_10s',horizon=0,horizon_unit='seconds',
            observed=float(r.voltage_v),estimate=float(r.expected_voltage_v) if ok else None,unit='V',
            interval=None if not ok else {'lower':float(r.expected_voltage_v-r.threshold_v),'upper':float(r.expected_voltage_v+r.threshold_v),'interpretation':'empirical residual band, no coverage guarantee'},
            data_quality='valid' if ok else r.status,model=r.model,model_version='battery_execution_v1',
            review=bool(r.review),notification=bool(r.notification),
            recommendation=r.recommendation if ok else 'Wait for sufficient valid measurements.',
            evidence_domain='retrospective_8_trip_voltage_pattern_screening',fault_probability=None))
    for r in lab.itertuples(index=False):
        events.append(dict(asset_id=r.asset_id,source_id='NASA_SECONDARY_CAPACITY',asset_type='laboratory_cell',
            component='battery',task='lab_soh_forecast',time_basis='recorded_discharge_cycle',as_of=int(r.origin_cycle),
            target='relative_capacity_soh',horizon=int(r.horizon_cycles),horizon_unit='recorded_cycles',
            observed=float(r.measured_soh_pct),estimate=float(r.forecast_soh_pct),unit='SOH_percent',
            interval={'lower':float(r.lower_pct),'upper':float(r.upper_pct),'interpretation':'source-calibrated empirical interval, no coverage guarantee'},
            data_quality='valid_secondary_capacity_measurement',model=r.model,model_version='battery_execution_v1',
            review=bool(r.measured_soh_pct>80 and r.forecast_soh_pct<=80),notification=False,
            recommendation=r.recommendation,evidence_domain='heldout_laboratory_capacity_research',fault_probability=None))
    required={'asset_id','source_id','asset_type','component','task','time_basis','as_of','target','horizon','horizon_unit','observed','estimate','unit','interval','data_quality','model','model_version','review','notification','recommendation','evidence_domain','fault_probability'}
    assert all(set(e)==required for e in events)
    assert all(e['fault_probability'] is None for e in events)
    assert all((e['asset_type']=='laboratory_cell')==e['asset_id'].startswith('NASA_LAB_') for e in events)
    # One object has exactly one time basis and one source domain.
    domains={}
    for e in events:domains.setdefault(e['asset_id'],set()).add(e['asset_type'])
    assert all(len(x)==1 for x in domains.values())
    (OUT/'healthcar_battery_events.jsonl').write_text('\n'.join(json.dumps(e,allow_nan=False) for e in events)+'\n')
    checks=[dict(check='common_output_schema',passed=True),dict(check='no_unlabeled_failure_probability',passed=True),dict(check='asset_domain_consistency',passed=True)]
    pd.DataFrame(checks).to_csv(OUT/'integration_checks.csv',index=False)
    return len(events),checks

def main():
    frame,audit=load_bmw();print('Primary BMW audit:',sum(x['source_rows'] for x in audit),'rows',len(frame),'complete windows',flush=True)
    monitor=run_monitoring(frame)
    nasa_csv=ROOT/'data/processed/nasa_capacity.csv'
    nasa=evaluate_unseen_cells(nasa_csv,OUT/'nasa_unseen_cells')
    print('NASA recalculation complete',flush=True)
    # Compare to immutable earlier published output, not to rounded presentation values.
    old=ROOT/'reference/nasa_summary_by_horizon.csv'
    reference=pd.read_csv(old)
    compare=nasa['summary'].merge(reference,on='horizon',suffixes=('_new','_reference'))
    diffs={c:float(np.max(np.abs(compare[c+'_new']-compare[c+'_reference']))) for c in ['mean_cell_model_mae_pp','mean_cell_persistence_mae_pp','mean_cell_drift_mae_pp']}
    assert max(diffs.values())<1e-8,diffs
    dump(OUT/'nasa_reproduction_check.json',dict(passed=True,max_absolute_differences=diffs))
    thresholds=run_threshold_study(nasa_csv,OUT/'nasa_unseen_cells/heldout_cell_predictions.csv',OUT/'nasa_thresholds')
    external=evaluate_external(nasa_csv,ROOT/'data/raw/CALCE_CS2_cycle_level_dataset.csv',OUT/'calce_external')
    print('CALCE external rerun complete',flush=True)
    old_calce=pd.read_csv(ROOT/'reference/calce_pooled.csv')
    new_calce=external['pooled']
    merged=new_calce.merge(old_calce,on='horizon',suffixes=('_new','_reference'))
    external_diffs={c:float(np.max(np.abs(merged[c+'_new']-merged[c+'_reference']))) for c in ['source_mae_pp','source_coverage','source_width_pp']}
    # The earlier connector-exported summary has only four decimal places.
    # Compare within one exported unit; retain full precision in the new output.
    assert max(external_diffs.values())<1e-4,external_diffs
    dump(OUT/'calce_reproduction_check.json',dict(passed=True,max_absolute_differences=external_diffs,tolerance=1e-4,reason='reference aggregate is a four-decimal export; full-precision source replay is authoritative'))
    n_replay,lab_checks=lab_replay(nasa_csv,nasa)
    event_count,integration_checks=export_common_contract()
    summary=dict(monitoring=monitor,nasa_summary=nasa['summary'].to_dict('records'),calce_summary=new_calce.to_dict('records'),
       raw_bmw_rows=sum(x['source_rows'] for x in audit),complete_bmw_windows=len(frame),nasa_capacity_rows=636,
       lab_replay_rows=n_replay,nasa_reproduction_passed=True,calce_reproduction_passed=True,
       common_contract_events=event_count,
       check_count=monitor['checks_total']+len(lab_checks)+len(integration_checks)+2,
       closure_scope='research subplan: road voltage-pattern monitoring and separate laboratory capacity forecasting with replay; no diagnosed faults or unified EV SOH',
       python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__)
    dump(OUT/'battery_execution_summary.json',summary)
    print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()

