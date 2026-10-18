"""Real TUM field *histogram* analysis, NOT a chronological fault detector.

Data source: TUMFTM/electric-vehicle-uds-dataset (CC BY-NC 4.0).
Histograms aggregate trips across time. y_values are histogram WEIGHTS;
do not describe sum(y_values) as rows, trips, or unique sensor samples.
"""
from __future__ import annotations
from pathlib import Path
import json
import numpy as np
import pandas as pd

SENSORS = {
    4: ("vehicle_speed", "km/h"),
    900: ("hv_soc", "%"),
    1200: ("hv_battery_voltage", "V"),
    1208: ("hv_temp_min", "°C"),
    1209: ("hv_temp_max", "°C"),
    1295: ("cell_voltage_delta", "V"),
    1288: ("cell_c_rate", "1/h"),
}
CARS = ("CUP1", "CUP2", "CUP3", "CUP4", "CUP5", "ID1", "ID2")
UPSTREAM_REPO = "https://github.com/TUMFTM/electric-vehicle-uds-dataset"

def histogram_statistics(blob: dict) -> dict:
    """Compute weighted statistics on the author's histogram centers.

    Values may be weighted frequencies/time or normalized exposure, not necessarily
    counts. Quantiles are discretized to available histogram bin centers.
    """
    x = np.asarray(blob['data']['x_values'], dtype=float)
    y = np.asarray(blob['data']['y_values'], dtype=float)
    if x.ndim != 1 or not len(x) or x.shape != y.shape:
        raise ValueError('Invalid x/y histogram dimensions')
    if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)) or np.any(y < 0) or np.any(np.diff(x) < 0):
        raise ValueError('Invalid histogram axis or weight')
    total = float(y.sum())
    if total <= 0:
        raise ValueError('Empty histogram')
    def q(frac: float) -> float:
        idx = min(int(np.searchsorted(np.cumsum(y), frac*total, side='left')), len(x)-1)
        return float(x[idx])
    mu = float(np.dot(x,y)/total)
    var = float(np.dot((x-mu)**2,y)/total)
    return dict(vehicle_id=blob['vehicle_id'], value_id=int(blob['value_id']),
                n_bins=len(x), hist_weight=total, mean=mu, std=float(np.sqrt(var)),
                q05=q(.05), q50=q(.5), q95=q(.95))

def load_original_histograms(directory: Path) -> pd.DataFrame:
    """Read original TUM data/json/track_* files, if downloaded by researcher."""
    data=[]
    for car in CARS:
        for sid in SENSORS:
            path=directory/f'track_{car}_{sid}.json'
            if not path.exists():
                raise FileNotFoundError(f'Missing original TUM histogram: {path}')
            with path.open(encoding='utf-8') as f:
                blob=json.load(f)
            if blob.get('state')!='track' or blob.get('vehicle_id')!=car or blob.get('value_id')!=sid:
                raise ValueError(f'Incorrect ID/state in {path}')
            stats=histogram_statistics(blob)
            stats['sha12']='local_unverified'
            data.append(stats)
    return pd.DataFrame(data)

def load_reference(path: Path) -> pd.DataFrame:
    df=pd.read_csv(path, dtype={'sha12':'string'})
    expected={(car,sid) for car in CARS for sid in SENSORS}
    actual=set(zip(df.vehicle_id,df.value_id))
    if len(df)!=len(expected) or actual!=expected:
        raise ValueError('Reference needs 49 unique, real TUM vehicle-sensor pairs')
    if df[['hist_weight','std','n_bins']].le(0).any().any():
        raise ValueError('Nonpositive distribution weight, dispersion or bins')
    if not ((df.q05<=df.q50)&(df.q50<=df.q95)).all():
        raise ValueError('Quantile ordering failed')
    df['sensor']=df.value_id.map(lambda x:SENSORS[int(x)][0])
    df['unit']=df.value_id.map(lambda x:SENSORS[int(x)][1])
    df['model_group']=df.vehicle_id.map(lambda x:'VW ID.3' if x.startswith('ID') else 'CUPRA Born')
    df['source_url']=df.apply(lambda r:f'{UPSTREAM_REPO}/blob/main/data/json/track_{r.vehicle_id}_{r.value_id}.json',axis=1)
    return df.sort_values(['value_id','vehicle_id']).reset_index(drop=True)

def compare_fleet(df: pd.DataFrame) -> tuple[pd.DataFrame,pd.DataFrame]:
    """Descriptive fleet analysis. No labels, no fault or health inference."""
    group=df.groupby(['sensor','unit','model_group'],as_index=False).agg(
        n_vehicles=('vehicle_id','nunique'), median_of_vehicle_medians=('q50','median'),
        average_of_vehicle_means=('mean','mean'), median_q95=('q95','median'))
    # A simple leave-one-vehicle-out robust deviation from the other six cars.
    # Despite including two car models, this is NOT a health anomaly score.
    deviations=[]
    for _,row in df.iterrows():
        peers=df[(df.value_id==row.value_id)&(df.vehicle_id!=row.vehicle_id)]['q50'].to_numpy()
        center=float(np.median(peers))
        mad=float(np.median(np.abs(peers-center)))
        scale=1.4826*mad
        # Zero MAD is common due to histogram binning. Don't substitute a fake scale.
        z=(float(row.q50)-center)/scale if scale>1e-8 else np.nan
        deviations.append({'vehicle_id':row.vehicle_id,'model_group':row.model_group,
                           'sensor':row.sensor,'unit':row.unit,'observed_median':row.q50,
                           'other_six_median':center,'other_six_MAD':mad,
                           'robust_deviation':z,
                           'large_descriptive_shift':bool(np.isfinite(z) and abs(z)>3.5),
                           'interpretation':'descriptive distribution shift ONLY; not a fault label'})
    return group, pd.DataFrame(deviations)

def draw_plots(df:pd.DataFrame, deviations:pd.DataFrame, out_dir:Path) -> None:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    out_dir.mkdir(parents=True,exist_ok=True)
    pivot=df.pivot(index='vehicle_id',columns='sensor',values='q50').reindex(CARS)
    fig,axs=plt.subplots(1,2,figsize=(11.3,4.2))
    a=pivot['vehicle_speed'];b=pivot['hv_temp_max']
    for car in CARS:
        axs[0].scatter(a[car],b[car],s=74,marker='s' if car.startswith('ID') else 'o')
        axs[0].annotate(car,(a[car],b[car]),xytext=(4,4),textcoords='offset points',fontsize=9)
    axs[0].set(xlabel='Fleet driving-speed median (km/h)',ylabel='Battery max-temperature median (°C)',
               title='Real EV field data: distributions, not faults')
    axs[0].grid(alpha=.2)
    select=['vehicle_speed','hv_soc','hv_battery_voltage','hv_temp_max','cell_voltage_delta','cell_c_rate']
    z=deviations.pivot(index='vehicle_id',columns='sensor',values='robust_deviation').reindex(index=CARS,columns=select)
    vals=np.clip(z.to_numpy(dtype=float),-5,5)
    im=axs[1].imshow(vals,vmin=-5,vmax=5,cmap='coolwarm',aspect='auto')
    axs[1].set_xticks(range(len(select)),[v.replace('_','\n') for v in select],fontsize=7)
    axs[1].set_yticks(range(len(CARS)),CARS)
    axs[1].set_title('Leave-one-out deviations (descriptive only)')
    fig.colorbar(im,ax=axs[1],shrink=.8,label='Robust deviation, clipped ±5')
    fig.suptitle('TUM UDS: 7 vehicles × 7 sensor histograms',fontsize=13)
    fig.tight_layout()
    fig.savefig(out_dir/'tum_fleet_distribution_comparison.png',dpi=170)
    plt.close(fig)
