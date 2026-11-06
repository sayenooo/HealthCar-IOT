"""Inventory and causal, source-scale extraction for the NASA IGBT data.

No fault labels, RUL labels or synthetic measurements are created.
Run with the original nested archive in data/raw/IGBTAgingData_04022009.zip.
"""
from pathlib import Path
import io,json,hashlib,zipfile,re
import numpy as np
import pandas as pd
import scipy.io
import xlrd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results';OUT.mkdir(exist_ok=True)
def dump(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def seq(value):
    if isinstance(value,dict):return [value]
    if isinstance(value,(list,np.ndarray)):return list(value)
    return []
def asfloat(x):
    try:return float(x)
    except (TypeError,ValueError):return float('nan')
def main():
    archive=ROOT/'data/raw/IGBTAgingData_04022009.zip'
    z=zipfile.ZipFile(archive);rows=[];files=[];steady=[];controllers=[]
    logname=next(n for n in z.namelist() if n.endswith('Device Aging log.xls'))
    book=xlrd.open_workbook(file_contents=z.read(logname))
    dump('aging_log.json',{s.name:[s.row_values(i) for i in range(s.nrows) if any(str(x).strip() for x in s.row_values(i))] for s in book.sheets()})
    # The log relates a/b/check sessions to the same physical Device 2--5.
    names=[n for n in z.namelist() if '/Aging Data/' in n and n.endswith('.mat')]
    for name in sorted(names):
        raw=z.read(name);m=scipy.io.loadmat(io.BytesIO(raw),simplify_cells=True)['measurement']
        dev='Device'+re.search(r'/Device (\d)/',name).group(1)
        session=Path(name).stem
        ss=[]
        for s in seq(m.get('steadyState',[])):
            if not isinstance(s,dict):continue
            t=asfloat(s.get('timeEpoch'));d=s.get('timeDomain',{})
            if not isinstance(d,dict):continue
            if not np.isfinite(t) or t<3e9:continue
            row=dict(device_id=dev,session_id=session,epoch=t)
            for k,v in d.items():row[k]=asfloat(v)
            ss.append(row)
        sd=pd.DataFrame(ss).sort_values('epoch') if ss else pd.DataFrame()
        steady.extend(ss)
        cc=[]
        for s in seq(m.get('pwmTempControllerState',[])):
            if not isinstance(s,dict):continue
            t=asfloat(s.get('timeEpoch'))
            if not np.isfinite(t) or t<3e9:continue
            cc.append(dict(device_id=dev,session_id=session,epoch=t,**{k:asfloat(s.get(k)) for k in ['lowTemp','highTemp','shutdownTemp','gateVoltage','supplyVoltage','switchingFrequency','dutyCycle','gateState']}))
        cd=pd.DataFrame(cc).sort_values('epoch') if cc else pd.DataFrame();controllers.extend(cc)
        trans=seq(m.get('transient',[]));invalid=0
        for index,tr in enumerate(trans):
            base=dict(device_id=dev,session_id=session,source_member=name,capture_index=index)
            if not isinstance(tr,dict) or not isinstance(tr.get('timeDomain'),dict):
                rows.append(dict(**base,usable=False,qc_reason='empty_transient'));invalid+=1;continue
            d=tr['timeDomain'];t=asfloat(tr.get('timeEpoch'))
            gate=np.asarray(d.get('gateEmitterVoltage',[]),dtype=float).ravel()
            vce=np.asarray(d.get('collectorEmitterVoltage',[]),dtype=float).ravel()
            if len(gate)<100 or len(gate)!=len(vce) or not np.isfinite(gate).all() or not np.isfinite(vce).all() or not np.isfinite(t) or t<3e9:
                rows.append(dict(**base,usable=False,qc_reason='invalid_waveform_or_time'));invalid+=1;continue
            lo,hi=np.quantile(gate,[.05,.95]);on=gate>5;off=gate<1
            r=dict(**base,usable=True,qc_reason='source_scale_only',epoch=t,samples=len(vce),dt=asfloat(d.get('dt')),
                gate_q05=lo,gate_q95=hi,gate_span=hi-lo,on_fraction=float(on.mean()),off_fraction=float(off.mean()),
                vce_median=float(np.median(vce)),vce_q99=float(np.quantile(vce,.99)),vce_max=float(vce.max()),
                vce_on_median=float(np.median(vce[on])) if on.sum()>=100 else np.nan,
                vce_off_median=float(np.median(vce[off])) if off.sum()>=100 else np.nan,
                switching_capture=bool(on.sum()>=100 and off.sum()>=100 and hi-lo>5))
            # Only the latest measurement at or before capture is eligible.
            for prefix,df,keys in [('recorded_',sd,['packageTemperature','heatSinkTemperature','ambientTemperature']),('setting_',cd,['lowTemp','highTemp','supplyVoltage','gateVoltage','switchingFrequency','dutyCycle','gateState'])]:
                if len(df):
                    eligible=df[df.epoch<=t]
                    if len(eligible):
                        last=eligible.iloc[-1];r[prefix+'age_s']=float(t-last.epoch)
                        r[prefix+'epoch']=float(last.epoch)
                        for k in keys:r[prefix+k]=asfloat(last.get(k))
            rows.append(r)
        files.append(dict(device_id=dev,session_id=session,member=name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),transient_records=len(trans),invalid_transients=invalid,steady_records=len(ss),controller_records=len(cc)))
        print(session,len(trans),invalid,flush=True)
    df=pd.DataFrame(rows);df.to_csv(OUT/'waveform_features.csv',index=False)
    pd.DataFrame(steady).to_csv(OUT/'steady_state_source_scale.csv',index=False)
    pd.DataFrame(controllers).to_csv(OUT/'controller_settings.csv',index=False)
    dump('source_members.json',files)
    usable=df[df.usable.fillna(False)].copy()
    summary=dict(status='AUDITED_NOT_MODEL_VALIDATED',archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        physical_devices=sorted(usable.device_id.unique().tolist()),sessions=len(files),transients=len(df),usable_waveforms=len(usable),
        switching_captures=int(usable.switching_capture.sum()),on_indicator_captures=int(usable.vce_on_median.notna().sum()),
        invalid_transients=int((~df.usable).sum()),
        warnings=['Collector-current drift ~600mA according to source Readme.',
          'Steady-state signals are unscaled; their temperatures are recorded context only, not calibrated truth.',
          'Missing switching edges prohibit a universal turn-off-peak target.',
          'a/b/check files are sessions of four devices, never independent device labels.',
          'A high gate threshold >5 source volts identifies waveform regions, not a certified switching-state classifier.',
          'Monitoring alerts cannot be labelled true/false faults from these data alone.',
          'No inverter-level validation; no assigned failure probability or RUL.'])
    dump('audit_summary.json',summary)
    g=usable.groupby(['device_id','session_id']).agg(captures=('capture_index','size'),switching=('switching_capture','sum'),vce_on=('vce_on_median','count'),start=('epoch','min'),end=('epoch','max'))
    g.to_csv(OUT/'session_summary.csv');print(g.to_string());print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
