"""Operational EV-telemetry anomaly scoring. No failure classification without labels."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

FIELDS=['pack_voltage_v','pack_current_a','pack_temp_c','soc_pct','vehicle_speed_kmh']

def validate_telemetry(frame):
    needed={'timestamp','vehicle_id',*FIELDS}
    missing=needed-set(frame.columns)
    if missing: raise ValueError(f'Input sensor fields missing: {sorted(missing)}')
    data=frame.copy()
    data['timestamp']=pd.to_datetime(data['timestamp'],errors='coerce',utc=True)
    data=data.sort_values(['vehicle_id','timestamp'])
    if data['timestamp'].isna().any(): raise ValueError('Invalid timestamps')
    if data.duplicated(['vehicle_id','timestamp']).any(): raise ValueError('Duplicate timestamp for vehicle')
    for f in FIELDS:
        data[f]=pd.to_numeric(data[f],errors='coerce')
    # Missing telemetry cannot be silently interpreted as a healthy reading.
    data['data_quality_alert']=data[FIELDS].isna().any(axis=1)
    data['range_alert']=~data['soc_pct'].between(0,100) | (data['vehicle_speed_kmh']<0)
    return data

def monitor(df,out_dir,contamination=0.05):
    out=Path(out_dir); out.mkdir(parents=True,exist_ok=True)
    df=validate_telemetry(df)
    df['anomaly_score']=np.nan
    df['anomaly_flag']=False
    df['message']='Insufficient evidence of an abnormal pattern'
    summary=[]
    for vehicle_id,g in df.groupby('vehicle_id'):
        idx=g.index
        good=g.loc[~(g['data_quality_alert']|g['range_alert'])]
        if len(good)<30:
            summary.append({'vehicle_id':vehicle_id,'n':len(g),'status':'insufficient_valid_rows'})
            continue
        # Calibration on earliest segment, excluding poor-quality rows.
        ntrain=max(25,int(len(good)*0.60))
        train=good.iloc[:ntrain]
        # First differences measure sudden changes without treating normal SOC
        # depletion as a fault. The sample interval must be near-constant.
        step_fields=['pack_voltage_v','pack_current_a','pack_temp_c','vehicle_speed_kmh']
        steps=g[step_fields].diff().fillna(0.0).rename(columns=lambda c: 'delta_'+c)
        good_steps=steps.loc[good.index]
        clf=IsolationForest(n_estimators=180,random_state=2026,contamination=contamination)
        clf.fit(good_steps.iloc[:ntrain])
        scored=clf.predict(good_steps)==-1
        df.loc[good.index,'anomaly_score']=-clf.score_samples(good_steps)
        df.loc[good.index,'anomaly_flag']=scored
        df.loc[good.index[scored],'message']='Unusual sensor pattern: review telemetry and request diagnostics if persistent'
        summary.append({'vehicle_id':vehicle_id,'n':len(g),'calibration_rows':ntrain,
                        'flagged':int(np.sum(scored)),'status':'scored'})
    df.loc[df['data_quality_alert'],'message']='Missing sensor data: check telemetry acquisition'
    df.loc[df['range_alert'],'message']='Implausible sensor reading: validate data before diagnostics'
    df['needs_review']=df['anomaly_flag'] | df['data_quality_alert'] | df['range_alert']
    df.to_csv(out/'telemetry_scored.csv',index=False)
    pd.DataFrame(summary).to_csv(out/'telemetry_summary.csv',index=False)
    return df

def simulated_demo(n=540, seed=2026):
    """Synthetic telemetry solely for exercising monitoring code.

    Injected anomalies are artificial and NOT evidence of detecting real EV faults.
    """
    rng=np.random.default_rng(seed)
    t=np.arange(n)
    time=pd.date_range('2026-10-01',periods=n,freq='min',tz='UTC')
    speed=np.clip(48+25*np.sin(t/32)+rng.normal(0,6,n),0,110)
    current=8+0.9*speed+12*np.sin(t/20)+rng.normal(0,8,n)
    voltage=390-0.08*current+rng.normal(0,1.3,n)
    temp=26+4*np.sin(t/125)+0.016*current+rng.normal(0,0.6,n)
    soc=85-np.cumsum(np.clip(current,0,150))*0.0019
    # Four artificial anomalies in the last third.
    injected=[i for i in [390,430,472,515] if i<n]
    if n>390: temp[390]+=33
    if n>430: voltage[430]-=105
    if n>472: current[472]+=260
    if n>515: speed[515]+=125
    df=pd.DataFrame({'timestamp':time,'vehicle_id':'DEMO_SYNTHETIC_EV',
                     'pack_voltage_v':voltage,'pack_current_a':current,
                     'pack_temp_c':temp,'soc_pct':np.clip(soc,0,100),
                     'vehicle_speed_kmh':speed,'injected_demo_anomaly':False})
    df.loc[injected,'injected_demo_anomaly']=True
    return df

def plot_demo(data,out_dir):
    fig,ax=plt.subplots(figsize=(10,4.6))
    ax.plot(pd.to_datetime(data['timestamp']),data['pack_temp_c'],label='Simulated pack temperature',lw=1)
    flagged=data[data['needs_review']]
    ax.scatter(pd.to_datetime(flagged['timestamp']),flagged['pack_temp_c'],label='Anomaly flags',s=28)
    ax.set(xlabel='Simulated time',ylabel='Pack temperature (°C)',title='Synthetic telemetry only: anomaly monitoring demonstration')
    ax.legend(); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(Path(out_dir)/'figures'/'synthetic_monitor_demo.png',dpi=160);plt.close(fig)
