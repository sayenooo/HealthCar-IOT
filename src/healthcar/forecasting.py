"""Leakage-aware SOH forecasting at 1, 5, and 10 discharge-cycle horizons.

Features observed at cycle t predict a label from cycle t+h.
Forecasts are *rolling origin*, NOT free-running multi-step paths.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

SEED=2026
FEATURES=['soh_now','soh_lag_1','soh_lag_3','change_1','trailing_slope_5','trailing_std_5','cycle_idx']

def load_cells(path):
    df=pd.read_csv(path)
    needed={'battery_id','discharge_index','capacity_ah'}
    if not needed.issubset(df.columns):
        raise ValueError(f'Missing columns: {needed-set(df.columns)}')
    if df[['battery_id','discharge_index','capacity_ah']].isna().any().any():
        raise ValueError('Missing key cycle or capacity values')
    if (df['capacity_ah']<=0).any() or df.duplicated(['battery_id','discharge_index']).any():
        raise ValueError('Invalid capacity or duplicate cycle identifier')
    df=df.sort_values(['battery_id','discharge_index']).copy()
    df['soh']=df['capacity_ah']/df.groupby('battery_id')['capacity_ah'].transform('first')
    return df

def make_samples(df,horizon):
    pieces=[]
    for ident, g in df.groupby('battery_id',sort=True):
        g=g.sort_values('discharge_index').copy().reset_index(drop=True)
        if len(g)<30: continue
        s=g['soh']
        g['soh_now']=s
        g['soh_lag_1']=s.shift(1)
        g['soh_lag_3']=s.shift(3)
        g['change_1']=s.diff()
        g['trailing_slope_5']=(s-s.shift(5))/5.0
        g['trailing_std_5']=s.rolling(6).std()
        g['cycle_idx']=g['discharge_index']
        g['future_soh']=s.shift(-horizon)
        g['target_cycle']=g['discharge_index'].shift(-horizon)
        n=len(g)
        # split by TARGET time; training labels do not cross validation boundary
        g['split']=np.where(g['target_cycle']<=int(0.6*n),'train',np.where(g['target_cycle']<=int(0.8*n),'validation','test'))
        g=g.dropna(subset=FEATURES+['future_soh'])
        g['horizon']=horizon
        pieces.append(g)
    return pd.concat(pieces,ignore_index=True)

def models():
    return {
       'persistence': None,
       'ridge': make_pipeline(StandardScaler(),Ridge(alpha=10.0)),
       'random_forest': RandomForestRegressor(n_estimators=180,min_samples_leaf=5,max_features=0.8,random_state=SEED,n_jobs=1),
    }

def score(y,pred):
    return {'mae_pp':float(100*mean_absolute_error(y,pred)), 'rmse_pp':float(100*np.sqrt(mean_squared_error(y,pred)))}

def evaluate(path,results_dir,horizons=(1,5,10)):
    out=Path(results_dir); (out/'figures').mkdir(parents=True,exist_ok=True)
    cells=load_cells(path)
    cells.to_csv(out/'battery_state_of_health.csv',index=False)
    percell=[]; predictions=[]; selected=[]
    for h in horizons:
        samples=make_samples(cells,h)
        samples.to_csv(out/f'features_h{h}.csv',index=False)
        train=samples[samples['split']=='train']
        val=samples[samples['split']=='validation']
        test=samples[samples['split']=='test']
        modelset=models()
        for name,model in modelset.items():
            if model is not None:
                model.fit(train[FEATURES],train['future_soh'])
            for split,chunk in [('validation',val),('test',test)]:
                p=chunk['soh_now'].to_numpy() if model is None else model.predict(chunk[FEATURES])
                for cell_id,g in chunk.assign(prediction=p).groupby('battery_id'):
                    met=score(g['future_soh'],g['prediction'])
                    percell.append({'horizon':h,'model':name,'split':split,'battery_id':cell_id,'n':len(g),**met})
                predictions.extend({'horizon':h,'model':name,'split':split,'battery_id':r.battery_id,
                                    'origin_cycle':int(r.discharge_index),'target_cycle':int(r.target_cycle),
                                    'actual_soh':float(r.future_soh),'predicted_soh':float(r.prediction)}
                                    for r in chunk.assign(prediction=p).itertuples())
        # choose by held-out validation only; preserve unselected models' test results for transparency
        val_perf=pd.DataFrame(percell)
        val_perf=val_perf[(val_perf['horizon']==h)&(val_perf['split']=='validation')].groupby('model')['mae_pp'].mean()
        winner=val_perf.idxmin()
        selected.append({'horizon':h,'validation_selected_model':winner,'validation_mean_cell_mae_pp':float(val_perf.loc[winner])})
    metrics=pd.DataFrame(percell)
    pred=pd.DataFrame(predictions)
    sel=pd.DataFrame(selected)
    metrics.to_csv(out/'forecast_metrics_by_cell.csv',index=False)
    pred.to_csv(out/'forecast_predictions.csv',index=False)
    sel.to_csv(out/'model_selection.csv',index=False)
    # cell-level visualization, real measured battery SOH
    fig,ax=plt.subplots(figsize=(10,5.2))
    for cell_id,g in cells.groupby('battery_id'):
        ax.plot(g['discharge_index'],100*g['soh'],label=cell_id,lw=1.7)
    ax.set(xlabel='Discharge cycle number',ylabel='SOH relative to first measured capacity (%)',title='NASA laboratory cells: observed capacity degradation')
    ax.axhline(80,ls='--',lw=1,label='80% reference (not a diagnosed failure)')
    ax.legend(ncol=3,fontsize=8); fig.tight_layout(); fig.savefig(out/'figures'/'soh_by_cell.png',dpi=165); plt.close(fig)
    # Actual vs predicted 5-step test for one cell
    selection=sel.loc[sel['horizon']==5,'validation_selected_model'].iloc[0]
    show=pred[(pred['horizon']==5)&(pred['model']==selection)&(pred['split']=='test')&(pred['battery_id']=='B0005')]
    fig,ax=plt.subplots(figsize=(9,4.5))
    ax.plot(show['target_cycle'],100*show['actual_soh'],label='Measured SOH',marker='.',lw=1.5)
    ax.plot(show['target_cycle'],100*show['predicted_soh'],label=f'{selection}: 5-cycle ahead',marker='.',lw=1.5)
    ax.set(xlabel='Target discharge cycle',ylabel='SOH (%)',title='True held-out test: rolling-origin 5-cycle forecasting')
    ax.legend(); fig.tight_layout(); fig.savefig(out/'figures'/'five_cycle_predictions.png',dpi=160); plt.close(fig)
    return cells, metrics, sel, pred

def cross_cell_test(df, results_dir, horizon=5):
    """Generalization experiment: B0018 never used in fitting or model selection.
    A 6-cycle warmup permits observed past-cycle features for the unseen cell.
    """
    data=make_samples(df,horizon)
    train=data[data['battery_id']!='B0018']
    test=data[data['battery_id']=='B0018']
    rows=[]
    for name,model in models().items():
        if model is not None: model.fit(train[FEATURES],train['future_soh'])
        prediction=test['soh_now'].values if model is None else model.predict(test[FEATURES])
        rows.append({'horizon':horizon,'model':name,'held_out_cell':'B0018','n':len(test),**score(test['future_soh'],prediction)})
    result=pd.DataFrame(rows)
    result.to_csv(Path(results_dir)/'unseen_cell_b0018.csv',index=False)
    return result
