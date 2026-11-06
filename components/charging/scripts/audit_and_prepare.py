"""Audit OSF charging recordings and build causal snapshots; does not train models."""
from pathlib import Path
from zipfile import ZipFile
import hashlib, json, re, sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
SIGNALS={'current':'HV_Battery_Current [A]','voltage':'HV_Battery_Voltage [V]',
 'status':'Charging_Status','temperature':'HV_Battery_Temperature','soc':'HV_Battery_SOC [%]'}
TTL={'current':.05,'voltage':.05,'status':.3,'temperature':2.,'soc':2.}
def sha(b):return hashlib.sha256(b).hexdigest()
def read_csv(p):
 try:d=pd.read_csv(p,encoding='utf-8');encoding='utf-8'
 except UnicodeDecodeError:d=pd.read_csv(p,encoding='cp1252');encoding='cp1252'
 aliases={'Time[s]':'Time [s]',
  'AE_CAN_FD::BundleHighVoltageStorage10msNo1::ActualValueCurrentHighVoltageStorage[A]':'HV_Battery_Current [A]',
  'AE_CAN_FD::BundleHighVoltageStorage10msNo1::ActualValueVoltageHighVoltageStorage[V]':'HV_Battery_Voltage [V]',
  'AE_CAN_FD::HighVoltagePowerManagement200msNo1::StatusCharging':'Charging_Status',
  'AE_CAN_FD::LastStateCallCharging::TemperatureHvb[°C]':'HV_Battery_Temperature'}
 return d.rename(columns=aliases),encoding
def token(pattern,name):
 m=re.search(pattern,name,re.I);return m.group(1) if m else None
def metadata(p):
 n=p.name
 return dict(category=p.relative_to(ROOT/'data/raw').parts[0],
  event_start_s=token(r'starts?_?(\d+(?:\.\d+)?)',n),
  duration_s=token(r'duration_?(\d+(?:\.\d+)?)s',n),
  soc_filename_pct=token(r'soc(\d+(?:\.\d+)?)%',n),
  vehicle_type=token(r'type_?(Type\d+|\d+|G28)',n),
  evse_token=token(r'pile_(.*?)_type',n) or token(r'_(zn|BSB|OEM)\.csv$',n),
  physical_ev_id=None,physical_evse_id=None)
def main():
 (ROOT/'results').mkdir(exist_ok=True);(ROOT/'data/processed').mkdir(exist_ok=True)
 archive=next((ROOT/'data/source').glob('High*.zip'))
 manifest=json.loads((ROOT/'data/source_manifest.json').read_text())
 for m in manifest:
  assert sha((ROOT/'data/source'/m['name']).read_bytes())==m['sha256'],m['name']
 with ZipFile(archive) as z:
  assert z.testzip() is None
  for n in z.namelist():
   assert not Path(n).is_absolute() and '..' not in Path(n).parts
  z.extractall(ROOT/'data/raw')
 rows=[];channels=[];grids=[];checks=[]
 for p in sorted((ROOT/'data/raw').rglob('*.csv')):
  d,encoding=read_csv(p);t=pd.to_numeric(d['Time [s]'],errors='coerce')
  identity=sha(str(p.relative_to(ROOT/'data/raw')).encode())[:16]
  meta=metadata(p)
  row=dict(trial_id=identity,path=str(p.relative_to(ROOT)),filename=p.name,encoding=encoding,rows=len(d),columns=len(d.columns),sha256=sha(p.read_bytes()),
   time_min_s=t.min(),time_max_s=t.max(),missing_time=int(t.isna().sum()),time_backsteps=int((t.diff()<0).sum()),time_duplicates=int(t.duplicated().sum()),**meta)
  # A duplicate content fingerprint ignores filenames and unrelated asynchronous channels.
  core=d[['Time [s]','HV_Battery_Current [A]','HV_Battery_Voltage [V]']].dropna(subset=['HV_Battery_Current [A]','HV_Battery_Voltage [V]'])
  row['core_fingerprint']=sha(pd.util.hash_pandas_object(core,index=False).values.tobytes())
  grid=pd.DataFrame({'time_s':np.arange(np.ceil(t.min()*10),np.floor(t.max()*10)+1)/10})
  grid['trial_id']=identity
  for key,col in SIGNALS.items():
   if col not in d:
    grid[key]=np.nan;grid[key+'_age_s']=np.nan;grid[key+'_source_s']=np.nan
    channels.append(dict(trial_id=identity,channel=key,present=False,nonmissing=0,conflicting_times=0));continue
   vals=pd.to_numeric(d[col],errors='coerce')
   z=pd.DataFrame({'t':t,'v':vals}).dropna(subset=['t','v']).sort_values('t')
   conflict=z.groupby('t').v.nunique();bad=conflict[conflict>1].index
   dt=z.t.diff();positive=dt[dt>0]
   channels.append(dict(trial_id=identity,channel=key,present=True,nonmissing=len(z),fraction_missing=float(vals.isna().mean()),minimum=vals.min(),maximum=vals.max(),distinct=int(vals.nunique()),negative=int(vals.lt(0).sum()),zero=int(vals.eq(0).sum()),median_interval_s=positive.median(),max_interval_s=positive.max(),conflicting_times=len(bad)))
   z=z.drop_duplicates('t',keep='last');z.loc[z.t.isin(bad),'v']=np.nan
   a=pd.merge_asof(grid[['time_s']],z,left_on='time_s',right_on='t',direction='backward')
   age=a.time_s-a.t;valid=age.ge(0)&age.le(TTL[key])&np.isfinite(a.v)
   grid[key]=a.v.where(valid).to_numpy();grid[key+'_age_s']=age.to_numpy();grid[key+'_source_s']=a.t.to_numpy()
   assert (grid[key+'_source_s'].le(grid.time_s)|grid[key+'_source_s'].isna()).all()
  # No negative-current clipping, zero replacement, or interpolation from the future.
  row['grid_rows']=len(grid);row['complete_current_voltage_rows']=int(grid[['current','voltage']].notna().all(axis=1).sum())
  event=float(meta['event_start_s']) if meta['event_start_s'] else np.nan
  row['pre_event_current_median_a']=grid.loc[grid.time_s.between(event-5,event,inclusive='left'),'current'].median()
  row['soc_measured_median_pct']=grid.soc.median() if grid.soc.notna().any() else np.nan
  row['event_start_in_record']=bool(t.min()<=event<=t.max())
  rows.append(row);grids.append(grid)
  checks.append(dict(check='read_and_causal_alignment_'+identity,passed=True))
 audit=pd.DataFrame(rows);channel=pd.DataFrame(channels);grid=pd.concat(grids,ignore_index=True)
 audit.to_csv(ROOT/'results/raw_file_audit.csv',index=False);channel.to_csv(ROOT/'results/raw_channel_audit.csv',index=False)
 grid.to_parquet(ROOT/'data/processed/charging_grid_100ms.parquet',index=False)
 # Whole trials and all byte-identical/core-identical recordings stay together.
 # Further condition-family/physical-unit splitting must be frozen before training.
 duplicates=audit[audit.core_fingerprint.duplicated(keep=False)]
 duplicates.to_csv(ROOT/'results/duplicate_recordings.csv',index=False)
 summary=dict(stage='audit_and_causal_preparation_only',files=len(audit),raw_rows=int(audit.rows.sum()),grid_rows=len(grid),complete_current_voltage_rows=int(audit.complete_current_voltage_rows.sum()),
  categories=audit.groupby('category').size().to_dict(),encodings=audit.encoding.value_counts().to_dict(),
  time_backsteps=int(audit.time_backsteps.sum()),time_duplicates=int(audit.time_duplicates.sum()),missing_time=int(audit.missing_time.sum()),
  files_missing_event_start=int(audit.event_start_s.isna().sum()),files_event_start_outside_record=int((audit.event_start_s.notna()&~audit.event_start_in_record).sum()),
  duplicate_core_files=len(duplicates),physical_ev_id_available=False,physical_evse_id_available=False,
  source_is_controlled_disturbance=True,unplanned_failure_outcome_available=False,models_trained=False,
  ttl_seconds=TTL,grid_step_seconds=.1,processing='backward as-of only; no interpolation, no zero replacement, no clipping of negative current',
  provenance_note='Published source describes adjacent-value interpolation during its own processing; primary pre-processing provenance is not known for each row. No strict live validity claimed.',
  checks=len(checks),all_checks_passed=True)
 pd.DataFrame(checks).to_csv(ROOT/'results/preparation_checks.csv',index=False)
 (ROOT/'results/preparation_summary.json').write_text(json.dumps(summary,indent=2))
 print(json.dumps(summary,indent=2));print(audit.groupby('category').agg(files=('trial_id','size'),rows=('rows','sum'),complete=('complete_current_voltage_rows','sum')).to_string())
if __name__=='__main__':main()
