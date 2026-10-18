"""Iteration 9: longitudinal BMS research on a stand-alone Bolt EV battery pack.

Input is a lossy 6-hour aggregation of the publisher's 836 hourly aggregates,
NOT SCUT driving data and NOT individual battery cell readings. There are no
verified failure labels. Original hourly current contains questionable values;
current is not modeled. Source is a standalone storage/inverter pack, not an EV trip.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler

SOURCE_URL = 'https://github.com/finepos/bolt-bicm-empirical-data/blob/main/11_hourly_pack_aggregates.csv'
SOURCE_GIT_BLOB_SHA = 'd97509ef11b4c5e8520227e6c8b30b26e48daa28'
SOURCE_HOURLY_ROWS = 836
SOURCE_DERIVED_FNV32 = 2930097300  # Independently checked against all publisher hourly values
START_UTC = pd.Timestamp('2026-03-23T12:00:00Z')
ENCODED_FIELDS = (
    'window_index','hours_present','sample_count','pack_voltage_decivolt',
    'cell_min_mv','cell_max_mv','delta_avg_decimv','delta_max_mv',
    'temp_max_decic','temp_min_decic','bad_current_hours',
    'bad_voltage_hours','inverted_temp_hours',
)
FEATURES = ['pack_voltage_v','cell_min_mv','cell_max_mv','cell_delta_avg_mv','cell_delta_max_mv','temp_max_c','temp_min_c']


def _signed_base36(token: str) -> int:
    if not token or any(char not in '0123456789abcdefghijklmnopqrstuvwxyz~' for char in token):
        raise ValueError('Invalid source-derived delta encoding')
    neg=token.startswith('~')
    chars=token[1:] if neg else token
    if not chars or '~' in chars:raise ValueError('Invalid sign in encoded integer')
    return (-1 if neg else 1)*int(chars,36)


def decode_six_hour_source(path: str | Path) -> pd.DataFrame:
    encoded=Path(path).read_text(encoding='utf-8').strip()
    records=encoded.split('/')
    last=[0]*len(ENCODED_FIELDS)
    decoded=[]
    for fragment in records:
        parts=fragment.split('.')
        if len(parts)!=len(ENCODED_FIELDS):
            raise ValueError('Incomplete source-derived observation')
        last=[x+_signed_base36(z) for x,z in zip(last,parts)]
        decoded.append(last.copy())
    fnv=2166136261
    for record in decoded:
        for number in record:
            fnv=((fnv^(int(number)&0xffffffff))*16777619)&0xffffffff
    if fnv!=SOURCE_DERIVED_FNV32:
        raise ValueError('Derived data checksum mismatch versus publisher hourly aggregate')
    values=pd.DataFrame(decoded,columns=ENCODED_FIELDS)
    if len(values)!=145 or int(values.iloc[0].window_index)!=0 or int(values.iloc[-1].window_index)!=193:
        raise ValueError('Published derived source version mismatch')
    if values.window_index.duplicated().any() or not values.window_index.is_monotonic_increasing:
        raise ValueError('Missing ordering or repeated window timestamp')
    df=pd.DataFrame({
        'timestamp_utc':START_UTC+pd.to_timedelta(values.window_index*6,unit='h'),
        'window_index':values.window_index,
        'hours_present':values.hours_present,
        'sample_count':values.sample_count,
        'pack_voltage_v':values.pack_voltage_decivolt/10,
        'cell_min_mv':values.cell_min_mv,
        'cell_max_mv':values.cell_max_mv,
        'cell_delta_avg_mv':values.delta_avg_decimv/10,
        'cell_delta_max_mv':values.delta_max_mv,
        'temp_max_c':values.temp_max_decic/10,
        'temp_min_c':values.temp_min_decic/10,
        'bad_current_hours':values.bad_current_hours,
        'bad_voltage_hours':values.bad_voltage_hours,
        'inverted_temp_hours':values.inverted_temp_hours,
    })
    validate_time_windows(df)
    return df


def validate_time_windows(df:pd.DataFrame)->None:
    required=set(FEATURES+['timestamp_utc','window_index','hours_present','sample_count',
                          'bad_current_hours','bad_voltage_hours','inverted_temp_hours'])
    if not required.issubset(df):raise ValueError('Missing observed BMS fields')
    if df.empty:raise ValueError('Empty real source')
    if df.window_index.duplicated().any() or not df.window_index.is_monotonic_increasing:
        raise ValueError('Chronological windows required')
    if not (df.sample_count>0).all() or not df[FEATURES].notna().all().all():
        raise ValueError('Invalid sensor values')
    if (df[['bad_current_hours','bad_voltage_hours','inverted_temp_hours']]<0).any().any():
        raise ValueError('Negative quality counts')


def quality_mask(df:pd.DataFrame)->pd.Series:
    """Conservative SOURCE DATA validity gate. Not a vehicle safety threshold."""
    return (
        df.hours_present.ge(3) & df.sample_count.ge(100) &
        df.pack_voltage_v.between(250,460) &
        df.cell_min_mv.between(2500,4600) &
        df.cell_max_mv.between(2500,4600) &
        df.cell_max_mv.ge(df.cell_min_mv) &
        df.cell_delta_avg_mv.between(0,500) &
        df.cell_delta_max_mv.between(0,500) &
        df.temp_min_c.between(-40,90) & df.temp_max_c.between(-40,90) &
        df.temp_min_c.le(df.temp_max_c) &
        df.bad_voltage_hours.eq(0) & df.inverted_temp_hours.eq(0)
    )


@dataclass(frozen=True)
class LongitudinalConfig:
    # Only chronological partitions, no shuffling or random train/test split
    train_fraction:float=.60
    calibration_fraction:float=.20
    alert_quantile:float=.95
    random_state:int=2026


def group_episodes(scored:pd.DataFrame)->pd.DataFrame:
    """Only adjacent six-hour bins can belong to one episode."""
    episodes=[];active=None
    for rec in scored.itertuples(index=False):
        if not (rec.segment=='test' and rec.quality_ok and rec.hybrid_review):
            if active is not None:episodes.append(active);active=None
            continue
        key=int(rec.window_index)
        if active is None or key != active['last_window_index']+1:
            if active is not None:episodes.append(active)
            active={'start_utc':str(rec.timestamp_utc),'end_utc':str(rec.timestamp_utc),
                    'start_window_index':key,'last_window_index':key,'windows':1}
        else:
            active['end_utc']=str(rec.timestamp_utc)
            active['last_window_index']=key
            active['windows']+=1
    if active is not None:episodes.append(active)
    return pd.DataFrame(episodes,columns=['start_utc','end_utc','start_window_index','last_window_index','windows'])


def fit_bms_novelty(df:pd.DataFrame, config:LongitudinalConfig=LongitudinalConfig()) -> tuple[pd.DataFrame,dict,pd.DataFrame]:
    validate_time_windows(df)
    if not (.1<config.train_fraction<.8 and .1<config.calibration_fraction<.5 and .5<config.alert_quantile<1):
        raise ValueError('Unsupported temporal partition or quantile')
    n=len(df);a=int(n*config.train_fraction); b=int(n*(config.train_fraction+config.calibration_fraction))
    if not (a>=30 and b-a>=15 and n-b>=15):raise ValueError('Insufficient chronological windows')
    quality=quality_mask(df)
    seq=df.copy().reset_index(drop=True)
    seq['segment']=np.where(seq.index<a,'train',np.where(seq.index<b,'calibration','test'))
    seq['quality_ok']=quality.to_numpy(dtype=bool)
    x=seq[FEATURES].to_numpy(dtype=float)
    train=seq.index[(seq.index<a)&seq.quality_ok]
    calib=seq.index[(seq.index>=a)&(seq.index<b)&seq.quality_ok]
    test=seq.index[(seq.index>=b)&seq.quality_ok]
    if min(len(train),len(calib),len(test))<10:
        raise ValueError('Not enough quality-controlled windows in each chronological part')
    scaler=RobustScaler().fit(x[train])
    model=IsolationForest(n_estimators=240,contamination='auto',random_state=config.random_state,n_jobs=1)
    model.fit(scaler.transform(x[train]))
    novelty=np.full(n,np.nan)
    eligible=np.flatnonzero(quality.to_numpy(dtype=bool))
    novelty[eligible]=-model.score_samples(scaler.transform(x[eligible]))
    threshold=float(np.quantile(novelty[calib],config.alert_quantile))
    spread_threshold=float(np.quantile(seq.loc[calib,'cell_delta_avg_mv'],config.alert_quantile))
    seq['spread_reference_threshold_mv']=spread_threshold
    seq['spread_review']=((seq.segment=='test') & seq.quality_ok &
                          (seq.cell_delta_avg_mv>spread_threshold))
    seq['novelty_score']=novelty
    seq['novelty_threshold_from_calibration']=threshold
    seq['novelty_alert']=(seq.segment=='test')&seq.quality_ok&(seq.novelty_score>threshold)
    seq['hybrid_review']=seq.spread_review|seq.novelty_alert
    seq['assessment']=np.select([
        ~seq.quality_ok,seq.novelty_alert&seq.spread_review,seq.spread_review,seq.novelty_alert,
    ],['DATA_QUALITY_REVIEW','NOVELTY_AND_HIGH_RELATIVE_CELL_SPREAD',
       'HIGH_RELATIVE_CELL_SPREAD','UNLABELED_BMS_NOVELTY'],default='NO_REVIEW_ALERT')
    testblock=seq.iloc[b:]
    episode_table=group_episodes(seq)
    summary={
        'iteration':9,
        'source_url':SOURCE_URL,
        'source_git_blob_sha':SOURCE_GIT_BLOB_SHA,
        'source_original_hourly_rows':SOURCE_HOURLY_ROWS,
        'source_derived_6h_windows':n,
        'pack_operated_in_a_real_driving_vehicle':False,
        'real_asset':'2022 Chevrolet Bolt EV 64kWh pack, operated as standalone stationary storage',
        'data_precision':'6-hour sample-count-weighted aggregates, rounded sensor means',
        'source_current_modeled':False,
        'source_bad_current_hours_gt_500A':4,
        'source_pack_voltage_hours_below_100V':3,
        'source_inverted_temperature_hours':54,
        'partitions':{'train':a,'calibration':b-a,'test':n-b},
        'usable_train':len(train),'usable_calibration':len(calib),'usable_test':len(test),
        'quality_excluded_windows_total':int((~quality).sum()),
        'test_quality_review_windows':int((~testblock.quality_ok).sum()),
        'calibrated_quantile':config.alert_quantile,
        'calibrated_novelty_score_threshold':round(threshold,6),
        'test_novelty_review_windows':int(testblock.novelty_alert.sum()),
        'test_spread_review_windows':int(testblock.spread_review.sum()),
        'test_hybrid_review_windows':int(testblock.hybrid_review.sum()),
        'test_hybrid_review_episode_count':len(episode_table),
        'calibrated_cell_delta_reference_mv':round(spread_threshold,6),
        'test_max_observed_mean_cell_delta_mv':float(testblock.cell_delta_avg_mv.max()),
        'test_observed_hours':int(testblock.hours_present.sum()),
        'test_elapsed_calendar_hours':int((testblock.window_index.iloc[-1]-testblock.window_index.iloc[0]+1)*6),
        'precision_recall_f1_available':False,'fault_labels_available':False,
        'false_positive_rate_available':False,'soh_forecast_for_this_pack':None,
        'validated_failure_probability':None,'scut_driving_csv_ingested':False,
        'scope_limitation':'STANDALONE BATTERY, NOT MULTICHANNEL IN-VEHICLE DRIVING',
        'owner_advisory':'For research review only. Investigate source quality and context; no vehicle fault diagnosis or driving advice.',
    }
    return seq,summary,episode_table


def derive_from_original_hourly(hourly_csv:str|Path)->pd.DataFrame:
    """Optional exact replication from downloaded publisher CSV; never fetches network.

    Inputs are SOURCE hourly aggregates; re-aggregation is sample-count weighted.
    Follows the precise integer rounding used in the compact *lossy* research copy.
    """
    raw=pd.read_csv(hourly_csv)
    required=['hour_utc','samples','pack_current_avg_a','pack_voltage_avg_v',
              'cell_min_avg_mv','cell_max_avg_mv','delta_avg_mv','delta_max_mv',
              'temp_max_avg_c','temp_min_avg_c']
    if not set(required).issubset(raw.columns):raise ValueError('Missing original CSV columns')
    if len(raw)<1:raise ValueError('Original hourly source empty')
    raw=raw.copy()
    raw['hour_utc']=pd.to_datetime(raw.hour_utc,utc=True,errors='raise')
    if raw.hour_utc.isna().any() or raw.hour_utc.duplicated().any() or not raw.hour_utc.is_monotonic_increasing:
        raise ValueError('Original source must be unique and chronologically ordered')
    for col in required[1:]:
        raw[col]=pd.to_numeric(raw[col],errors='raise')
        if not np.isfinite(raw[col]).all():raise ValueError('Non-finite original reading')
    if not (raw.samples>0).all():raise ValueError('Missing sampling weights')
    raw['window_index']=((raw.hour_utc-START_UTC).dt.total_seconds()//(3600*6)).astype(int)
    if (raw.window_index<0).any():raise ValueError('Hour precedes source origin')
    records=[]
    for i,g in raw.groupby('window_index',sort=True):
        weights=g.samples.to_numpy(dtype=float)
        def weighted(col,scale=1):
            return int(np.floor(np.average(g[col],weights=weights)*scale+0.5))
        records.append((int(i),len(g),int(g.samples.sum()),
            weighted('pack_voltage_avg_v',10),weighted('cell_min_avg_mv'),weighted('cell_max_avg_mv'),
            weighted('delta_avg_mv',10),int(g.delta_max_mv.max()),
            weighted('temp_max_avg_c',10),weighted('temp_min_avg_c',10),
            int((g.pack_current_avg_a.abs()>500).sum()),
            int((g.pack_voltage_avg_v<100).sum()),
            int((g.temp_min_avg_c>g.temp_max_avg_c).sum())))
    packed=pd.DataFrame(records,columns=ENCODED_FIELDS)
    df=pd.DataFrame({
        'timestamp_utc':START_UTC+pd.to_timedelta(packed.window_index*6,unit='h'),
        'window_index':packed.window_index,
        'hours_present':packed.hours_present,
        'sample_count':packed.sample_count,
        'pack_voltage_v':packed.pack_voltage_decivolt/10,
        'cell_min_mv':packed.cell_min_mv,
        'cell_max_mv':packed.cell_max_mv,
        'cell_delta_avg_mv':packed.delta_avg_decimv/10,
        'cell_delta_max_mv':packed.delta_max_mv,
        'temp_max_c':packed.temp_max_decic/10,
        'temp_min_c':packed.temp_min_decic/10,
        'bad_current_hours':packed.bad_current_hours,
        'bad_voltage_hours':packed.bad_voltage_hours,
        'inverted_temp_hours':packed.inverted_temp_hours,
    })
    validate_time_windows(df)
    return df
