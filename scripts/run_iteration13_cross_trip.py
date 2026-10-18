"""HealthCar BDAPP Iteration 13: eight BMW i3 trip holdouts.

Real recorded BMW i3 trip samples only. Four new trips contain 10-s rounded
means transcribed from original CSV; four prior 5-s rounded means are re-binned
into 10-s approximations. No fault labels, no failure-rate estimates.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, IsolationForest
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error

from run_iteration12_bmw_multichannel import (
    PACK_DIR as PRIOR_DIR, PROVENANCE as PRIOR_PROVENANCE,
    decode_pack as decode_prior,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'derived' / 'bmw_i3_10s'
OUT = ROOT / 'results' / 'iteration13' / 'REAL_BMW_I3_EIGHT_TRIPS'
SOURCE = 'https://github.com/HardikJain98/Temperature-Prediction-in-EVs/tree/master/dataset'
SOURCE_INFO = {
    'TripA01': {'source_rows': 10090, 'n_windows': 101, 'fnv32': 3106026527, 'blob_sha': 'f03f283b51ab4bbdf6980f2d27eebd8251b0ed54'},
    'TripA13': {'source_rows': 7160, 'n_windows': 72, 'fnv32': 237649107, 'blob_sha': 'eb529c1a99f511620c73a59ba91118233bfba7c6'},
    'TripA18': {'source_rows': 8808, 'n_windows': 89, 'fnv32': 3951843098, 'blob_sha': '4c2d8dd2307bdab591cf14126aa1ff29d1e388d6'},
    'TripA24': {'source_rows': 5322, 'n_windows': 54, 'fnv32': 161994098, 'blob_sha': 'fe44129362d10c170a2d8a866263eb77afc0e963'},
}
SCALES = np.array([10,10,10,10,10,100.0])
SIGNALS = ['speed_kmh','voltage_v','current_a','battery_temp_c','soc_pct','accel_mps2']
X_FEATURES = ['speed_kmh','accel_mps2','voltage_v','battery_temp_c','soc_pct']
IF_FEATURES = ['speed_kmh','accel_mps2','voltage_v','current_a','battery_temp_c','soc_pct']
REGIMES = ['stationary','urban','fast']


def decode_new(path: Path) -> pd.DataFrame:
    name = path.stem
    if name not in SOURCE_INFO:
        raise ValueError('Unexpected trip')
    s = path.read_text(encoding='utf-8').strip()
    vals = np.zeros(6,dtype=np.int64)
    checksum = 2166136261
    decoded = []
    for line in s.split(';'):
        tokens = line.split('.')
        if len(tokens) != 6: raise ValueError('Unexpected number of sensor fields')
        for j,t in enumerate(tokens):
            vals[j] += int(t,36)
            checksum = ((checksum ^ (int(vals[j]) & 0xffffffff))*16777619)&0xffffffff
        decoded.append(vals.copy())
    info=SOURCE_INFO[name]
    if len(decoded)!=info['n_windows'] or checksum!=info['fnv32']:
        raise ValueError(f'{name}: corrupted source aggregation')
    d=pd.DataFrame(np.asarray(decoded,float)/SCALES,columns=SIGNALS)
    d.insert(0,'time_s',np.arange(len(d))*10.)
    d.insert(0,'trip_id',name)
    d['aggregation']='direct_10s_quantized'
    return d


def approximate_prior_10s(name: str) -> pd.DataFrame:
    src=decode_prior(PRIOR_DIR/f'{name}.pack36')
    src['bin']=(src['time_s']//10).astype(int)
    d=src.groupby('bin',as_index=False)[SIGNALS].mean()
    d.insert(0,'time_s',d.pop('bin')*10.)
    d.insert(0,'trip_id',name)
    d['aggregation']='mean_of_prior_quantized_5s'
    return d


def loading() -> pd.DataFrame:
    files = [decode_new(DATA/f'{t}.pack36') for t in SOURCE_INFO]
    files.extend(approximate_prior_10s(t) for t in PRIOR_PROVENANCE)
    df=pd.concat(files,ignore_index=True)
    cols=SIGNALS+['time_s']
    if df[cols].isna().any().any():raise ValueError('Missing sensors')
    if not (df['speed_kmh'].between(-.5,220)&df['voltage_v'].between(200,500)&df['soc_pct'].between(0,100)&df['battery_temp_c'].between(-30,65)).all():
        raise ValueError('Implausible sensor value')
    if not all(g.time_s.is_monotonic_increasing and g.time_s.is_unique for _,g in df.groupby('trip_id')):
        raise ValueError('Invalid time order')
    # Positive source current = charge; negative = discharge.
    df['power_kw']=-df['voltage_v']*df['current_a']/1000.
    df['speed_regime']=np.select([df.speed_kmh<2,df.speed_kmh<60],['stationary','urban'],default='fast')
    return df


def splits(df:pd.DataFrame,heldout:str):
    tr,cal=[],[]
    if heldout not in df.trip_id.unique(): raise ValueError('heldout trip missing')
    for trip,g in df.groupby('trip_id',sort=True):
        if trip==heldout:continue
        n=max(1,int(.7*len(g)))
        tr.append(g.iloc[:n]);cal.append(g.iloc[n:])
    a,b,c=pd.concat(tr).copy(),pd.concat(cal).copy(),df.loc[df.trip_id==heldout].copy()
    if not (set(a.index).isdisjoint(b.index) and set(a.index).isdisjoint(c.index) and set(b.index).isdisjoint(c.index)):
        raise AssertionError('Leakage between partitions')
    return a,b,c


def fit_models(train):
    m={
        'Median':None,
        'Ridge':make_pipeline(StandardScaler(),Ridge(alpha=10.0)),
        'RandomForest':RandomForestRegressor(n_estimators=120,min_samples_leaf=4,max_features=.8,random_state=42,n_jobs=1),
    }
    for k,v in m.items():
        if v is not None:v.fit(train[X_FEATURES],train['power_kw'])
    return m


def model_predict(model,d,train):
    if model is None:return np.full(len(d),float(np.median(train.power_kw)))
    return model.predict(d[X_FEATURES])


def calibrate_regime_thresholds(cal:pd.DataFrame,residual:np.ndarray,q=.975,min_group=12):
    residual=np.asarray(residual,dtype=float)
    if len(cal)!=len(residual):raise ValueError('mismatched calibration')
    global_threshold=float(np.quantile(residual,q))
    thresholds={'global':global_threshold}
    for name in REGIMES:
        v=residual[cal.speed_regime.to_numpy()==name]
        thresholds[name]=float(np.quantile(v,q)) if len(v)>=min_group else global_threshold
    return thresholds


def apply_regime_thresholds(test, residual, thresholds):
    return np.asarray(residual)>np.array([thresholds[str(s)] for s in test.speed_regime])


def count_episodes(flags):
    a=np.asarray(flags,dtype=bool)
    return int(np.count_nonzero(a & ~np.r_[False,a[:-1]]))


def cooldown_notifications(flags,shift_guard,cooldown=6):
    """Suppress duplicate notifications and any model-shift intervals, past-only.

    `cooldown` is a fixed user-interface policy, not a calibrated fault threshold.
    """
    a=np.asarray(flags,dtype=bool)
    s=np.asarray(shift_guard,dtype=bool)
    if len(a)!=len(s) or cooldown<1:raise ValueError('Invalid policy configuration')
    out=np.zeros(len(a),dtype=bool)
    last=-cooldown
    for i in range(len(a)):
        if s[i]: continue
        if a[i] and i-last>=cooldown:
            out[i]=True;last=i
    return out


def past_only_shift_guard(flags,window=12,required=9):
    a=np.asarray(flags,dtype=bool);out=np.zeros(len(a),dtype=bool)
    if not 1<=required<=window:raise ValueError('Invalid guard')
    for i in range(window-1,len(a)):
        out[i]=np.count_nonzero(a[i-window+1:i+1])>=required
    return out


def one_fold(df,heldout):
    train,cal,test=splits(df,heldout)
    models=fit_models(train)
    c_mae={k:float(mean_absolute_error(cal.power_kw,model_predict(v,cal,train))) for k,v in models.items()}
    selected=min(['Ridge','RandomForest'],key=lambda k:(c_mae[k],k))
    model=models[selected]
    pc=model_predict(model,cal,train);pt=model_predict(model,test,train)
    rc=np.abs(cal.power_kw.to_numpy()-pc);rt=np.abs(test.power_kw.to_numpy()-pt)
    thresholds=calibrate_regime_thresholds(cal,rc)
    global_flags=rt>thresholds['global']
    regime_flags=apply_regime_thresholds(test,rt,thresholds)
    scaler=StandardScaler().fit(train[IF_FEATURES]);iso=IsolationForest(n_estimators=120,contamination='auto',random_state=42,n_jobs=1)
    iso.fit(scaler.transform(train[IF_FEATURES]))
    novelty_cal=-iso.score_samples(scaler.transform(cal[IF_FEATURES]))
    novelty_test=-iso.score_samples(scaler.transform(test[IF_FEATURES]))
    novelty_threshold=float(np.quantile(novelty_cal,.975))
    novelty_flags=novelty_test>novelty_threshold
    global_combined=global_flags|novelty_flags
    combined=regime_flags|novelty_flags
    shift=past_only_shift_guard(combined)
    notices=cooldown_notifications(combined,shift)
    d=test[['trip_id','time_s','speed_kmh','voltage_v','current_a','battery_temp_c','soc_pct','power_kw','speed_regime']].copy()
    for key,val in {'predicted_power_kw':pt,'residual_kw':rt,'global_residual_alert':global_flags,'regime_residual_alert':regime_flags,'novelty_alert':novelty_flags,'combined_alert':combined,'shift_guard':shift,'notification':notices}.items():d[key]=val
    m={
        'test_trip':heldout,'source_rows':SOURCE_INFO[heldout]['source_rows'] if heldout in SOURCE_INFO else PRIOR_PROVENANCE[heldout]['source_rows'],
        'n_test':len(test),'n_train':len(train),'n_calibration':len(cal),
        'selected_model':selected,'test_mae_kw':float(mean_absolute_error(test.power_kw,pt)),
        'median_baseline_mae_kw':float(mean_absolute_error(test.power_kw,model_predict(None,test,train))),
        'calibration_mae_kw':c_mae[selected],
        'global_flags':int(global_combined.sum()),'regime_flags':int(combined.sum()),
        'regime_episodes':count_episodes(combined),'shift_windows':int(shift.sum()),
        'notifications':int(notices.sum()),
        'median_speed_kmh':float(test.speed_kmh.median()),
        'median_temp_c':float(test.battery_temp_c.median()),
        'calibration_threshold_global_kw':thresholds['global'],
        'calibration_threshold_stationary_kw':thresholds['stationary'],
        'calibration_threshold_urban_kw':thresholds['urban'],
        'calibration_threshold_fast_kw':thresholds['fast'],
    }
    cm=[{'test_trip':heldout,'model':name,'calibration_mae_kw':c_mae[name], 'test_mae_kw':float(mean_absolute_error(test.power_kw,model_predict(mdl,test,train))),'selected':name==selected} for name,mdl in models.items()]
    return m,cm,d


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    df=loading()
    df.to_csv(OUT/'bmw_real_10s_aggregates.csv',index=False)
    metrics=[];comparison=[];screens=[]
    for name in sorted(df.trip_id.unique()):
        a,b,c=one_fold(df,name)
        metrics.append(a);comparison.extend(b);screens.append(c)
    md=pd.DataFrame(metrics);cd=pd.DataFrame(comparison);sd=pd.concat(screens,ignore_index=True)
    md.to_csv(OUT/'leave_one_trip_out_metrics.csv',index=False)
    cd.to_csv(OUT/'model_comparison.csv',index=False)
    sd.to_csv(OUT/'heldout_monitoring.csv',index=False)
    fig,axs=plt.subplots(4,2,figsize=(13,12))
    for ax,(name,g) in zip(axs.ravel(),sd.groupby('trip_id',sort=True)):
        ax.plot(g.time_s/60,g.power_kw,label='Measured kW',lw=1)
        ax.plot(g.time_s/60,g.predicted_power_kw,label='Expected kW',lw=1)
        al=g.loc[g.combined_alert]
        ax.scatter(al.time_s/60,al.power_kw,color='#D97757',s=14,label='Research review')
        ax.set_title(f'{name}  ·  MAE {md.set_index("test_trip").loc[name,"test_mae_kw"]:.2f} kW',fontsize=10)
        ax.set_xlabel('Trip elapsed (min)');ax.set_ylabel('Discharge power (kW)');ax.grid(alpha=.18)
    axs[0,0].legend(fontsize=7,ncol=2)
    fig.suptitle('HealthCar · Eight real BMW i3 trips · Leave-one-trip-out screening',fontsize=14)
    fig.tight_layout(rect=[0,0,1,.97]);fig.savefig(OUT/'eight_trip_real_ev_screening.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.5,4.2))
    x=np.arange(len(md));w=.32
    ax.bar(x-w/2,md['global_flags'],width=w,label='Global residual + novelty')
    ax.bar(x+w/2,md['regime_flags'],width=w,label='Regime residual + novelty')
    ax.set_xticks(x,md['test_trip'],rotation=25);ax.set_ylabel('Flagged 10-second windows')
    ax.set_title('Alarm load under two calibration policies')
    ax.grid(axis='y',alpha=.2);ax.legend(fontsize=8);fig.tight_layout();fig.savefig(OUT/'calibration_policy_comparison.png',dpi=160);plt.close(fig)
    report={
        'claim_scope':'unlabeled real EV operational anomaly screening, NOT true fault detection',
        'data_source':SOURCE,'raw_rows_total':sum(z['source_rows'] for z in SOURCE_INFO.values())+sum(z['source_rows'] for z in PRIOR_PROVENANCE.values()),
        'num_trips':len(md),'derived_10s_windows':len(df),
        'sampling_note':'4 direct 10-second rounded window averages; 4 approximated by averaging archived 5-second rounded window means. Not original 10 Hz telemetry.',
        'sources':{**SOURCE_INFO,**PRIOR_PROVENANCE},
        'protocol':'Leave-one-complete-trip-out; other trips first 70% training, later 30% calibration; no held-out trip access for model selection, scaling, IF fitting or thresholds.',
        'model_selection':'min calibration MAE of Ridge/RandomForest, without held-out test influence',
        'alert_calibration':'97.5% residual and novelty quantiles of OTHER trips calibration; per speed regime only if >=12 calibration observations, otherwise global.',
        'regimes':'stationary speed<2; urban speed<60; fast speed>=60 km/h; fixed before evaluation',
        'inference_policy':'fixed 9 / trailing 12 high flags marks model shift; fixed 6-window notification cooldown; no clinical/safety meaning.',
        'pooled_test_mae_kw':float(np.average(md.test_mae_kw,weights=md.n_test)),
        'pooled_baseline_mae_kw':float(np.average(md.median_baseline_mae_kw,weights=md.n_test)),
        'global_flag_count':int(md.global_flags.sum()),
        'regime_flag_count':int(md.regime_flags.sum()),
        'notification_count':int(md.notifications.sum()),
        'shift_window_count':int(md.shift_windows.sum()),
        'limits':['No fault labels; precision, recall, FPR of true failures unknowable','Only one BMW i3, eight trips (not independent vehicles)','Small sample after 10-second aggregation','Monitoring targets instantaneous load behavior, not future failure probability','Original raw CSV not bundled; source links, SHA and verification script included'],
    }
    (OUT/'results_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('raw_rows_total','num_trips','derived_10s_windows','pooled_test_mae_kw','pooled_baseline_mae_kw','global_flag_count','regime_flag_count','notification_count','shift_window_count')},indent=2))
    print(md[['test_trip','n_test','selected_model','test_mae_kw','median_baseline_mae_kw','global_flags','regime_flags','shift_windows','notifications']].to_string(index=False))
    return report


if __name__=='__main__':main()
