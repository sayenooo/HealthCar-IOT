"""Posthoc full-source audit of disclosed NC2023 misses. No model or test scoring."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,json,tarfile,heapq,sys,io
import numpy as np
import pandas as pd
from restricted_source_reader import load

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/error_analysis_20261029'
METRICS=['cell_voltage_spread_mean','cell_voltage_spread_max','temperature_spread_mean','temperature_spread_max']
ARCHIVED=['cell_voltage_spread__mean','cell_voltage_spread__max','temperature_spread__mean','temperature_spread__max']
CHANNELS=['volt','current','soc','max_single_volt','min_single_volt','max_temp','min_temp','timestamp']

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def json_default(value):
    if isinstance(value,np.generic):return value.item()
    raise TypeError('Unsupported JSON metadata type '+type(value).__name__)

def summary(x):
    a=np.asarray(x)
    return dict(zip(['median','q90','q99','max'],map(float,[np.median(a),np.quantile(a,.9),np.quantile(a,.99),np.max(a)])))

def process(source,archive):
    output=OUT/source;output.mkdir(parents=True,exist_ok=True)
    if (output/'source_summary.json').exists():raise RuntimeError('Preserve existing error-analysis results')
    cached=pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').set_index('car')
    cohorts=pd.read_csv(OUT/'vehicle_cohorts.csv');cohorts=cohorts[cohorts.source==source].set_index('car')
    targets=set(map(int,cohorts[cohorts.cohort=='common_missed'].index))
    arrays=defaultdict(list);hashes=defaultdict(list);heaps=defaultdict(list)
    seen_hash={};cross_hashes=set();counts=Counter();label_codes=defaultdict(Counter)
    labels={};columns=None;case_records=defaultdict(list);traces={};qc=Counter();segments=defaultdict(set)
    total=0
    with tarfile.open(archive,'r|gz') as tar:
        for member in tar:
            if not member.isfile():continue
            if 'label/' in member.name and member.name.endswith('.csv'):
                frame=pd.read_csv(io.BytesIO(tar.extractfile(member).read()))
                if {'car','label'}<=set(frame.columns):labels.update({int(c):int(y) for c,y in zip(frame.car,frame.label)})
                continue
            if member.name.endswith('column.pkl'):
                columns=load(tar.extractfile(member).read());continue
            if not member.name.endswith('.pkl'):continue
            raw=tar.extractfile(member).read();a,metadata=load(raw)
            total+=1;car=int(metadata['car']);counts[car]+=1
            if a.shape!=(128,8):qc['invalid_shape']+=1;continue
            if not np.isfinite(a).all():qc['nonfinite']+=1;continue
            if not np.all(np.diff(a[:,7])>0):qc['nonincreasing_time']+=1;continue
            if car not in cached.index:qc['unknown_vehicle']+=1;continue
            code=str(metadata['label']);label_codes[car][code]+=1
            if int(code!='00')!=int(cached.loc[car,'label']):qc['metadata_label_mismatch']+=1
            v=a[:,3]-a[:,4];t=a[:,5]-a[:,6]
            qc['negative_voltage_spread_rows']+=int(np.sum(v<0));qc['negative_temperature_spread_rows']+=int(np.sum(t<0))
            values=np.array([v.mean(),v.max(),t.mean(),t.max()],dtype=float)
            digest=hashlib.sha256(np.ascontiguousarray(a[:,:7],dtype='<f8').tobytes()).digest()
            if digest in seen_hash and seen_hash[digest]!=car:cross_hashes.add(digest)
            else:seen_hash.setdefault(digest,car)
            idx=len(arrays[car]);arrays[car].append(values);hashes[car].append(digest)
            rank=int(hashlib.sha256(member.name.encode()).hexdigest(),16);heap=heaps[car]
            item=(-rank,member.name,idx,digest)
            if len(heap)<256:heapq.heappush(heap,item)
            elif rank < -heap[0][0]:heapq.heapreplace(heap,item)
            segment=str(metadata.get('charge_segment','unknown'));segments[car].add(segment)
            if car in targets:
                case_records[car].append(dict(index=idx,member=member.name,label_code=code,charge_segment=segment,mileage=float(metadata.get('mileage',float('nan'))),start_relative_time=float(a[0,7]),end_relative_time=float(a[-1,7]),soc_start=float(a[0,2]),soc_end=float(a[-1,2]),current_mean=float(a[:,1].mean()),**dict(zip(METRICS,map(float,values)))))
                current=traces.setdefault(car,{})
                for kind,value in [('first',0.),('peak_voltage',values[1]),('peak_temperature',values[3])]:
                    if kind not in current or (kind!='first' and value>current[kind]['value']):
                        current[kind]=dict(value=float(value),member=member.name,digest=digest,signal=a.copy(),metadata=metadata)
            if total%50000==0:print(json.dumps(dict(source=source,snippets=total)),flush=True)
    if list(columns)!=CHANNELS:raise ValueError('Source channel definitions differ')
    allrows=[];case_files=[];trace_arrays={};trace_meta=[];matching=[]
    for car,values in sorted(arrays.items()):
        a=np.stack(values);valid=np.array([h not in cross_hashes for h in hashes[car]])
        all_valid=a[valid];kept=[i for _,_,i,h in heaps[car] if h not in cross_hashes]
        selected=a[kept]
        if not len(all_valid) or not len(selected):raise ValueError('Empty cleaned vehicle')
        row=dict(source=source,car=car,label=int(cached.loc[car,'label']),cohort=cohorts.loc[car,'cohort'],raw_snippets=int(counts[car]),clean_snippets=len(all_valid),selected_snippets=len(selected),charge_segments=len(segments[car]),metadata_label_codes=json.dumps(dict(label_codes[car]),sort_keys=True))
        for k,metric in enumerate(METRICS):
            for scope,x in [('full',all_valid[:,k]),('selected',selected[:,k])]:
                for stat,value in summary(x).items():row[f'{scope}__{metric}__{stat}']=value
            old_median=float(cached.loc[car,'median__'+ARCHIVED[k]]);old_q90=float(cached.loc[car,'q90__'+ARCHIVED[k]])
            row[f'archived__{metric}__median']=old_median;row[f'archived__{metric}__q90']=old_q90
            matching.append(dict(source=source,car=car,metric=metric,median_matches=abs(old_median-row[f'selected__{metric}__median'])<=1e-10,q90_matches=abs(old_q90-row[f'selected__{metric}__q90'])<=1e-10,cached_sample_count_matches=int(cached.loc[car,'snippets_sampled'])==len(selected)))
        allrows.append(row)
        if car in targets:
            case=pd.DataFrame(case_records[car]);case['selected_in_256_reservoir']=case['index'].isin(kept);case['clean_signal']=valid[case['index'].to_numpy()]
            filename=f'EV_{car}_snippets.csv.gz';case.to_csv(output/filename,index=False,compression='gzip');case_files.append(filename)
            for kind,trace in traces[car].items():
                if trace['digest'] in cross_hashes:continue
                key=f'{source}_EV{car}_{kind}';trace_arrays[key]=trace['signal']
                trace_meta.append(dict(array_key=key,source=source,car=car,kind=kind,member=trace['member'],metadata=trace['metadata'],posthoc_selected=True,signal_sha256=trace['digest'].hex(),selected_in_256_reservoir=any(n==trace['member'] for _,n,_,h in heaps[car] if h not in cross_hashes)))
    vehicle=pd.DataFrame(allrows);vehicle.to_csv(output/'vehicle_summaries.csv',index=False)
    pd.DataFrame(matching).to_csv(output/'archived_reconstruction_checks.csv',index=False)
    np.savez_compressed(output/'illustrative_traces.npz',**trace_arrays);(output/'illustrative_traces.json').write_text(json.dumps(trace_meta,indent=2,default=json_default))
    result=dict(source=source,archive_sha256=sha(archive),raw_snippets=total,data_vehicles=len(vehicle),declared_labels=len(labels),declared_without_signals=sorted(set(labels)-set(arrays)),qc=dict(qc),cross_vehicle_duplicate_hashes=len(cross_hashes),cross_vehicle_duplicate_occurrences=int(sum(sum(h in cross_hashes for h in hs) for hs in hashes.values())),raw_metadata_labels_match_cached=all(labels.get(int(car))==int(y) for car,y in zip(cached.index,cached.label)),all_archived_selected_metrics_reconstructed=all(x['median_matches'] and x['q90_matches'] and x['cached_sample_count_matches'] for x in matching),target_missed_evs=len(targets),case_files=case_files,global_calendar_or_fault_onset_verified=False,scope='Posthoc development-source audit; no new classifier, accepted threshold or battery PASS. Metadata labels are not treated as per-snippet fault-onset truth.')
    (output/'source_summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

def compare():
    tables=[pd.read_csv(OUT/s/'vehicle_summaries.csv') for s in ['brand1','brand2','brand3']]
    d=pd.concat(tables,ignore_index=True);flags=[];reference=[]
    for source,g in d.groupby('source'):
        normal=g[g.label==0]
        for metric in METRICS:
            columns={'q90':f'selected__{metric}__q90','selected_max':f'selected__{metric}__max','full_max':f'full__{metric}__max'}
            cutoffs={k:float(normal[c].quantile(.95)) for k,c in columns.items()}
            reference.append(dict(source=source,metric=metric,normal_evs=len(normal),**cutoffs))
            for r in g.to_dict('records'):
                q90=r[columns['q90']];selected=r[columns['selected_max']];full=r[columns['full_max']]
                hidden=q90<=cutoffs['q90'] and selected>cutoffs['selected_max']
                omitted=selected<=cutoffs['selected_max'] and full>cutoffs['full_max'] and full>selected+1e-10
                flags.append(dict(source=source,car=int(r['car']),label=int(r['label']),cohort=r['cohort'],metric=metric,q90=q90,selected_max=selected,full_max=full,aggregation_tail_flag=hidden,sampling_peak_flag=omitted,selected_fraction=r['selected_snippets']/r['clean_snippets'],interpretation='Descriptive source-normal95th references, not a fault diagnosis or accepted FPR threshold. Full-history maxima are exposure-length sensitive.'))
    f=pd.DataFrame(flags);f.to_csv(OUT/'descriptive_tail_flags.csv',index=False);pd.DataFrame(reference).to_csv(OUT/'normal_reference_cutoffs.csv',index=False);d.to_csv(OUT/'all_vehicle_summaries.csv',index=False)
    cohorts=pd.read_csv(OUT/'vehicle_cohorts.csv')
    records=[]
    for (source,car),q in f.groupby(['source','car']):
        row=dict(source=source,car=int(car),label=int(q.iloc[0].label),cohort=q.iloc[0].cohort,aggregation_tail_flag_any=bool(q.aggregation_tail_flag.any()),sampling_peak_flag_any=bool(q.sampling_peak_flag.any()))
        records.append(row)
    flags_by_ev=pd.DataFrame(records);flags_by_ev.to_csv(OUT/'vehicle_error_categories.csv',index=False)
    outcome=dict(status='POSTHOC_DESCRIPTIVE_ONLY',source_evs=len(d),anomalous_evs=int(sum(d.label==1)),common_missed_evs=int(sum(d.cohort=='common_missed')),counts=flags_by_ev.groupby('cohort')[['aggregation_tail_flag_any','sampling_peak_flag_any']].sum().to_dict(),full_battery_ev_validation_passed=False,DTI_scored=False,limitations=['Cohort was selected using prior development errors; associations are not causal explanations.','Normal reference includes all development normals, not an independent or deployment calibration.','No snippet-specific failure-onset annotations; retained raw excerpts cannot prove a fault cause.','Full-history maximum depends on number/duration of observations; compare with normal controls and do not train on snippet counts.'])
    (OUT/'summary.json').write_text(json.dumps(outcome,indent=2));print(json.dumps(outcome),flush=True)

def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/analyze_error_sources.py RAW_ARCHIVE_DIRECTORY')
    raw=Path(sys.argv[1]);freeze=json.loads((ROOT/'protocols/error_analysis_20261029_freeze.json').read_text())
    assert all(sha(ROOT/p)==h for p,h in freeze['hashes'].items())
    for source in ['brand3','brand2','brand1']:
        process(source,raw/f'battery_{source}.tar.gz')
    compare()
    assert all(sha(ROOT/p)==h for p,h in freeze['hashes'].items())

if __name__=='__main__':main()
