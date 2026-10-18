"""Inference for an already-observed series from one battery.

This is a short-horizon research forecast. It must not be called a fault risk.
"""
from pathlib import Path
import pandas as pd
import numpy as np
import joblib
from .forecasting import load_cells,FEATURES,models,make_samples
from .advisories import battery_health_advice


def export_selected_models(capacity_csv, model_selection_csv, folder):
    """Fit only train+validation targets (80%), leave final 20% untouched by fitting."""
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    dataset=load_cells(capacity_csv)
    selected=pd.read_csv(model_selection_csv)
    artifacts=[]
    for row in selected.itertuples():
        horizon=int(row.horizon)
        name=row.validation_selected_model
        samples=make_samples(dataset,horizon)
        historical=samples[samples.split.isin(['train','validation'])]
        estimator=models()[name]
        if estimator is not None:
            estimator.fit(historical[FEATURES],historical['future_soh'])
        record={'horizon':horizon,'selected_model':name,'feature_names':FEATURES,
                'estimator':estimator,'training_sample_count':len(historical),
                'capacity_reference':'first measured discharge capacity of each cell',
                'training_source':'NASA PCoE lab cells secondary capacity extraction',
                'prediction_type':'rolling-origin short horizon SOH; not failure risk or real EV prediction'}
        filepath=folder/f'soh_h{horizon}.joblib'
        joblib.dump(record,filepath)
        artifacts.append(filepath)
    return artifacts


def newest_feature_row(group):
    """Only history through the latest observed discharge event; no target required."""
    g=group.sort_values('discharge_index')
    if len(g)<6: raise ValueError('At least six measured discharge capacities are required')
    s=g['soh'].to_numpy(dtype=float)
    latest={'soh_now':s[-1],'soh_lag_1':s[-2],'soh_lag_3':s[-4],
            'change_1':s[-1]-s[-2],'trailing_slope_5':(s[-1]-s[-6])/5,
            'trailing_std_5':float(np.std(s[-6:],ddof=1)),
            'cycle_idx':float(g['discharge_index'].iloc[-1])}
    return pd.DataFrame([latest],columns=FEATURES)


def predict_latest(capacity_csv,model_path,battery_id):
    d=load_cells(capacity_csv)
    g=d[d.battery_id.eq(battery_id)]
    if g.empty: raise ValueError(f'No battery {battery_id} in {capacity_csv}')
    record=joblib.load(model_path)
    row=newest_feature_row(g)
    if record['feature_names']!=list(row.columns): raise ValueError('Checkpoint schema mismatch')
    raw_prediction=row.soh_now.iloc[0] if record['estimator'] is None else float(record['estimator'].predict(row)[0])
    prediction=float(np.clip(raw_prediction,0,1.1))
    return {'battery_id':battery_id,'origin_cycle':int(g.discharge_index.iloc[-1]),
            'forecast_cycle':int(g.discharge_index.iloc[-1]+record['horizon']),
            'horizon_cycles':int(record['horizon']),
            'observed_soh_percent':float(100*row.soh_now.iloc[0]),
            'forecast_soh_percent':float(100*prediction),
            'model_name':record['selected_model'],
            'research_only':True,
            'recommendation':battery_health_advice(float(row.soh_now.iloc[0]),prediction,record['horizon'])}
