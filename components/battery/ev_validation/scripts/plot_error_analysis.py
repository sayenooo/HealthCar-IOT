"""Scientific plots and descriptive tables for the disclosed raw-source audit."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score,average_precision_score

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/error_analysis_20261029'
METRICS=['cell_voltage_spread_mean','cell_voltage_spread_max','temperature_spread_mean','temperature_spread_max']

def main():
    figdir=OUT/'figures';figdir.mkdir(exist_ok=True)
    data=pd.read_csv(OUT/'all_vehicle_summaries.csv');cohorts=pd.read_csv(OUT/'vehicle_error_categories.csv')
    metrics=[]
    for source,g in data.groupby('source'):
        for kind in METRICS:
            for scope in ['selected','full']:
                for stat in ['median','q90','q99','max']:
                    x=g[f'{scope}__{kind}__{stat}'];metrics.append(dict(source=source,feature=kind,scope=scope,stat=stat,auc=roc_auc_score(g.label,x),AP=average_precision_score(g.label,x),interpretation='Descriptive source-level feature association only; all EVs previously exposed. No model acceptance.'))
    pd.DataFrame(metrics).to_csv(OUT/'univariate_descriptive_associations.csv',index=False)
    cases=data[data.cohort=='common_missed'].merge(cohorts[['source','car','aggregation_tail_flag_any','sampling_peak_flag_any']],on=['source','car'],validate='one_to_one')
    qc=pd.read_csv(OUT/'brand2_temperature_roundoff.csv');qc['source']='brand2'
    cases=cases.merge(qc[['source','car','below_minus_point1','min_spread']],on=['source','car'],how='left',validate='one_to_one')
    cases['selected_fraction']=cases.selected_snippets/cases.clean_snippets
    cases.to_csv(OUT/'nineteen_case_summary.csv',index=False)
    styles={'normal':('#A2A8AF','Normal EV',17),'ever_detected_anomaly':('#257C86','Anomalous EV detected by at least one model',25),'common_missed':('#CB4B4B','Anomalous EV missed by v7/v8/v9',42)}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,2,figsize=(11,8))
    for metric,ax in zip(METRICS,axes.flat):
        frames=[]
        for source,g in data.groupby('source'):
            normal=g[g.label==0]
            xcol=f'selected__{metric}__q90';ycol=f'full__{metric}__max'
            q=g.copy();xs=normal[xcol].to_numpy();ys=normal[ycol].to_numpy()
            q['xrank']=[np.mean(xs<=v) for v in q[xcol]];q['yrank']=[np.mean(ys<=v) for v in q[ycol]];frames.append(q)
        combined=pd.concat(frames)
        for group,(color,label,size) in styles.items():
            q=combined[combined.cohort==group];ax.scatter(q.xrank,q.yrank,c=color,s=size,label=label,alpha=.7,edgecolors='none')
        ax.axvline(.95,color='#727780',ls='--',lw=.8);ax.axhline(.95,color='#727780',ls='--',lw=.8)
        ax.set(xlim=(-.02,1.05),ylim=(-.02,1.05),title=metric.replace('_',' '),xlabel='Archived q90: percentile among source-matched normal EVs',ylabel='Full-history peak: normal-EV percentile')
        ax.grid(alpha=.13)
    handles,labels=axes.flat[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',ncol=1,frameon=False,bbox_to_anchor=(.5,.005))
    fig.suptitle('19 persistent misses: tails and source sampling\nPosthoc description; dashed 95th-percentile lines are not accepted alarm thresholds',fontsize=12)
    fig.tight_layout(rect=(0,.09,1,.93));fig.savefig(figdir/'overview_19_misses.png',dpi=160);plt.close(fig)
    figure_index=[]
    for source in ['brand1','brand2','brand3']:
        meta=json.loads((OUT/source/'illustrative_traces.json').read_text())
        with np.load(OUT/source/'illustrative_traces.npz',allow_pickle=False) as arrays:
            for car in sorted({int(x['car']) for x in meta}):
                rows=[x for x in meta if int(x['car'])==car]
                order={'first':0,'peak_voltage':1,'peak_temperature':2};rows.sort(key=lambda x:order[x['kind']])
                fig,axes=plt.subplots(3,len(rows),figsize=(12,7),squeeze=False)
                for col,record in enumerate(rows):
                    a=arrays[record['array_key']];x=a[:,7]-a[0,7]
                    ax=axes[0,col];ax.plot(x,a[:,3],label='max cell voltage',color='#275D9B');ax.plot(x,a[:,4],label='min cell voltage',color='#5FA5CC');ax.set_ylabel('Stored cell voltage');ax.legend(fontsize=7,loc='best')
                    title='first archived example' if record['kind']=='first' else record['kind'].replace('_',' ')
                    ax.set_title(title+'\nRetained by 256-snippet sampling: '+str(record['selected_in_256_reservoir']),fontsize=9)
                    ax=axes[1,col];ax.plot(x,a[:,5],label='max temperature',color='#C55F33');ax.plot(x,a[:,6],label='min temperature',color='#DDAA44');ax.set_ylabel('Stored temperature');ax.legend(fontsize=7,loc='best')
                    ax=axes[2,col];ax.plot(x,a[:,1],color='#625096',label='current');ax.set_ylabel('Stored current',color='#625096');twin=ax.twinx();twin.plot(x,a[:,2],color='#348A67',label='SOC');twin.set_ylabel('Stored SOC',color='#348A67');twin.spines['right'].set_visible(True);ax.set_xlabel('Elapsed within-snippet source time')
                    for rr in range(3):axes[rr,col].grid(alpha=.15)
                fig.suptitle(f'{source} EV{car}: persistent development miss\nIllustrative excerpts selected after observing errors; not fault-onset annotations',fontsize=12)
                fig.tight_layout(rect=(0,0,1,.92));name=f'{source}_EV{car}.png';fig.savefig(figdir/name,dpi=140);plt.close(fig)
                figure_index.append(dict(source=source,car=car,figure='figures/'+name))
    (OUT/'figure_index.json').write_text(json.dumps(figure_index,indent=2))
    print(json.dumps(dict(case_figures=len(figure_index),overview='figures/overview_19_misses.png',descriptive_feature_associations=len(metrics))))

if __name__=='__main__':main()
