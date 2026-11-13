"""Original charging-post history fast path: no future outcome leakage."""
import hashlib
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'components/charging/scripts')]
from charging_runtime import ChargingSessionRiskRuntime, CAT, FLAGS, NUM, SOURCES

POST=next(iter(SOURCES['session_source']['posts']))


def bundle():
    return dict(protocol_sha256=hashlib.sha256(
        (ROOT/'components/charging/session_risk_protocol.json').read_bytes()).hexdigest(),
        features=NUM+CAT, numeric=NUM, categorical=CAT,
        selected='train_prevalence', train_prevalence=.2, threshold=.5)


def completion(rowid, end, *, delayed=False):
    end=pd.Timestamp(end)
    return {CAT[0]:POST,CAT[1]:'A',CAT[2]:'B','row_id':rowid,
        'source_id':f'Figshare28182251v3:row_{rowid}',
        'start':end-pd.Timedelta(minutes=10),'end':end,
        'reported_at':end+pd.Timedelta(hours=3) if delayed else end,
        **{k:int(k==('is_EV_fault' if rowid%2 else 'is_user_stop')) for k in FLAGS}}


def original_slow_features(runtime,t):
    a=np.asarray(sorted((end,i,avail,tech,target)
        for i,(end,avail,tech,target) in runtime._completed.items()),dtype=np.int64).reshape(-1,5)
    known=a[(a[:,0]<t.value)&(a[:,2]<t.value)]
    out={}
    for w in (7,30):
        hist=known[known[:,0]>=t.value-w*86400*10**9]
        n=len(hist)
        out[f'log_completed_{w}d']=float(np.log1p(n))
        out[f'technical_rate_{w}d']=float((hist[:,3].sum()+1)/(n+10))
        out[f'target30_rate_{w}d']=float((hist[:,4].sum()+1)/(n+10))
    prior=known[-1] if len(known) else None
    out['has_history']=int(prior is not None)
    out['previous_session_technical']=int(prior[3]) if prior is not None else 0
    out['hours_since_previous_end']=min((t.value-int(prior[0]))/3.6e12,720.) if prior is not None else 720.
    out['history_max_end_ns']=int(prior[0]) if prior is not None else -1
    return out


def exercise(delayed=False):
    runtime=ChargingSessionRiskRuntime(POST,bundle())
    for rowid,end in enumerate(('2021-06-29 14:00:00','2021-06-30 09:00:00',
                                '2021-06-30 09:00:00','2021-07-01 09:00:00')):
        runtime.record_completion(completion(rowid,end,delayed=(delayed and rowid==3)))
    for clock in ('2021-06-30 09:00:00','2021-06-30 09:00:01',
                  '2021-07-01 08:30:00','2021-07-01 09:00:00',
                  '2021-07-01 10:00:00','2021-07-01 13:00:00',
                  '2021-07-09 10:00:00','2021-07-31 10:00:00'):
        now=pd.Timestamp(clock)
        actual=runtime._features_at(now,{c:'A' for c in CAT})
        expected=original_slow_features(runtime,now)
        for key,value in expected.items():
            assert actual[key]==value,(clock,key,actual[key],value)
    assert (runtime._history_fast is not None)==(not delayed)
    return runtime


def test_same_end_and_report_fast_prefix_matches_original_features():
    exercise(False)


def test_delayed_report_uses_original_two_clock_fallback():
    exercise(True)


def test_completion_invalidates_prefix_cache():
    runtime=exercise(False)
    t=pd.Timestamp('2021-07-02 09:00:00')
    runtime.record_completion(completion(7,t))
    assert runtime._history_fast is None
    now=t+pd.Timedelta(seconds=1)
    actual=runtime._features_at(now,{c:'A' for c in CAT})
    assert all(actual[k]==v for k,v in original_slow_features(runtime,now).items())
