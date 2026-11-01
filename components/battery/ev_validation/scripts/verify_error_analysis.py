"""Independent reconstruction of case counts, aggregates, peak flags and trace links."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/error_analysis_20261029'
METRICS=['cell_voltage_spread_mean','cell_voltage_spread_max','temperature_spread_mean','temperature_spread_max']

def main():
    checks=[]
    def check(name,value):
        checks.append(dict(check=name,passed=bool(value)))
        if not value:raise AssertionError(name)
    freeze=json.loads((ROOT/'protocols/error_analysis_20261029_freeze.json').read_text())
    check('Fixed raw-audit script/cohort/protocol/input hashes unchanged',all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items()))
    data=pd.read_csv(OUT/'all_vehicle_summaries.csv');cohort=pd.read_csv(OUT/'vehicle_cohorts.csv');flags=pd.read_csv(OUT/'descriptive_tail_flags.csv');categories=pd.read_csv(OUT/'vehicle_error_categories.csv')
    check('347uniqueEVs retain55anomalous and292normal labels',len(data)==347 and sum(data.label==1)==55 and sum(data.label==0)==292 and not data.duplicated(['source','car']).any())
    common=cohort[(cohort.label==1)&(cohort[['v7','v8','v9']]==0).all(axis=1)]
    check('Exactly19persistent misses with10/6/3source distribution',len(common)==19 and common.groupby('source').size().to_dict()=={'brand1':10,'brand2':6,'brand3':3})
    check('All347raw/source labels agree with prior cohort labels',data.merge(cohort,on=['source','car']).eval('label_x==label_y').all())
    check('Allselected counts at most256 and never exceed clean/full counts',((data.selected_snippets<=256)&(data.selected_snippets<=data.clean_snippets)&(data.clean_snippets<=data.raw_snippets)).all())
    reconstruction=[];total=0;trace_ok=True;case_ok=True;trace_slots=0
    for source in ['brand1','brand2','brand3']:
        summary=json.loads((OUT/source/'source_summary.json').read_text());total+=summary['raw_snippets']
        reconstruction.append(pd.read_csv(OUT/source/'archived_reconstruction_checks.csv'))
        check(source+' finite shape time labels and voltage order pass raw audit',all(summary['qc'].get(k,0)==0 for k in ['invalid_shape','nonfinite','nonincreasing_time','unknown_vehicle','metadata_label_mismatch','negative_voltage_spread_rows']) and summary['raw_metadata_labels_match_cached'])
        meta=json.loads((OUT/source/'illustrative_traces.json').read_text())
        arrays=np.load(OUT/source/'illustrative_traces.npz',allow_pickle=False)
        for car in common.loc[common.source==source,'car']:
            table=pd.read_csv(OUT/source/f'EV_{car}_snippets.csv.gz');row=data[(data.source==source)&(data.car==car)].iloc[0]
            full=table[table.clean_signal];selected=table[table.selected_in_256_reservoir]
            case_ok &= len(table)==row.raw_snippets and len(full)==row.clean_snippets and len(selected)==row.selected_snippets
            for name in METRICS:
                for prefix,t in [('full',full),('selected',selected)]:
                    observed=np.array([np.median(t[name]),np.quantile(t[name],.9),np.quantile(t[name],.99),np.max(t[name])])
                    expected=np.array([row[f'{prefix}__{name}__{stat}'] for stat in ['median','q90','q99','max']])
                    case_ok &= np.allclose(observed,expected,rtol=0,atol=1e-10)
            for record in [r for r in meta if int(r['car'])==int(car)]:
                a=arrays[record['array_key']];trace_slots+=1
                digest=hashlib.sha256(np.ascontiguousarray(a[:,:7],dtype='<f8').tobytes()).hexdigest()
                q=table[table.member==record['member']]
                trace_ok &= len(q)==1 and a.shape==(128,8) and np.isfinite(a).all() and np.all(np.diff(a[:,7])>0) and digest==record['signal_sha256']
                values=np.array([(a[:,3]-a[:,4]).mean(),(a[:,3]-a[:,4]).max(),(a[:,5]-a[:,6]).mean(),(a[:,5]-a[:,6]).max()])
                trace_ok &= np.allclose(values,q[METRICS].to_numpy()[0],rtol=0,atol=1e-10)
    rec=pd.concat(reconstruction)
    check('700582published raw fragments audited',total==700582)
    check('2776archived median/q90values and347sample counts reconstructed',len(rec)==347*4 and rec[['median_matches','q90_matches','cached_sample_count_matches']].all().all())
    check('All19per-fragment tables independently reconstruct selected/full summaries',case_ok)
    check('57illustrative trace slots link to source records and their exact hashes',trace_slots==57 and trace_ok)
    independent=[]
    for source,g in data.groupby('source'):
        normal=g[g.label==0]
        for name in METRICS:
            cols=[f'selected__{name}__q90',f'selected__{name}__max',f'full__{name}__max']
            q90,smax,fmax=[float(np.percentile(normal[c],95)) for c in cols]
            for r in g.to_dict('records'):
                a=r[cols[0]]<=q90 and r[cols[1]]>smax
                b=r[cols[1]]<=smax and r[cols[2]]>fmax and r[cols[2]]>r[cols[1]]+1e-10
                independent.append(dict(source=source,car=r['car'],metric=name,aggregation_tail_flag=a,sampling_peak_flag=b))
    independent=pd.DataFrame(independent);key=['source','car','metric']
    expected=flags.sort_values(key).reset_index(drop=True);actual=independent.sort_values(key).reset_index(drop=True)
    check('All1388descriptive tail/sampling flags reconstruct from normal references',expected[key+['aggregation_tail_flag','sampling_peak_flag']].equals(actual[key+['aggregation_tail_flag','sampling_peak_flag']]))
    grouped=independent.groupby(['source','car'])[['aggregation_tail_flag','sampling_peak_flag']].any().reset_index()
    check('UniqueEVflag categories agree across all347EVs',categories.sort_values(['source','car'])[['aggregation_tail_flag_any','sampling_peak_flag_any']].reset_index(drop=True).to_numpy().tolist()==grouped.sort_values(['source','car'])[['aggregation_tail_flag','sampling_peak_flag']].reset_index(drop=True).to_numpy().tolist())
    check('All19case plots and descriptive overview exist',len(list((OUT/'figures').glob('brand*_EV*.png')))==19 and (OUT/'figures/overview_19_misses.png').exists())
    tq=pd.read_csv(OUT/'brand2_temperature_roundoff.csv');ts=json.loads((OUT/'temperature_roundoff_summary.json').read_text())
    affected=set(tq.loc[tq.below_minus_point1>0,'car']);missed=set(common.loc[common.source=='brand2','car'])
    check('Temperature-order severity and absence from common misses reproduce',int(tq.total_rows.sum())==ts['total_rows'] and int(tq.below_minus_point1.sum())==ts['below_minus_point1'] and float(tq.min_spread.min())==ts['minimum_spread'] and set(ts['affected_vehicle_ids'])==affected and not affected&missed and ts['roundoff_only']==bool(tq.below_minus1e9.sum()==0))
    result=json.loads((OUT/'summary.json').read_text())
    check('Error analysis creates no batteryPASS or DTItest',result['full_battery_ev_validation_passed'] is False and result['DTI_scored'] is False)
    out=ROOT/'reports/verification_error_analysis';out.mkdir(exist_ok=True)
    (out/'summary.json').write_text(json.dumps(dict(all_passed=True,checks=checks,scope='Arithmetic, source reconstruction and trace linkage only; not independent predictive validation'),indent=2))
    print(json.dumps(dict(checks=len(checks),all_passed=True)))

if __name__=='__main__':main()
