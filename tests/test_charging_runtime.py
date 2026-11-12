"""Causality, source isolation and atomic inference failures for Charging."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'components/charging/scripts')]
from charging_runtime import (ChargingCurrentRuntime, ChargingSessionRiskRuntime,
    ChargingInferenceError, SOURCES, F, NUM, CAT, FLAGS, protocol_hash)

class Regression:
    def __init__(self, output): self.output = output
    def predict(self, frame): return self.output

class Probability:
    classes_ = np.array([0,1])
    def __init__(self, p): self.p = p
    def predict_proba(self, frame): return np.tile([1-self.p,self.p],(len(frame),1))

@pytest.fixture
def current():
    trial = next(iter(SOURCES['trials']))
    return ChargingCurrentRuntime(trial, dict(fold=SOURCES['trials'][trial]['fold'], features=list(F),
        name='persistence', q90_a=.2, threshold_a=.1, protocol_sha256=protocol_hash('monitoring_protocol.json')))

def sample(r, i, **changes):
    t = round(r.binding['first_snapshot']+i/10,9)
    return dict(trial_id=r.trial_id,source_id=r.source_id,time_s=t,current=-5.,voltage=400.,
        current_age_s=0.,voltage_age_s=0.,current_source_s=t,voltage_source_s=t)|changes

def warm(r):
    for i in range(6): result = r.step(sample(r,i))
    return result

@pytest.fixture
def risk():
    return ChargingSessionRiskRuntime(SOURCES['session_source']['posts'][0],dict(
        selected='causal_charger_history30',model=None,calibrator=None,train_prevalence=.1,
        threshold=.15,features=NUM+CAT,numeric=NUM,categorical=CAT,
        protocol_sha256=protocol_hash('session_risk_protocol.json')))

def start(r, row_id=1, **changes):
    return {CAT[0]:r.post_id,CAT[1]:'ShoppingMall',CAT[2]:'Tongxiang','row_id':row_id,
        'source_id':'Figshare28182251v3:row_'+str(row_id),'start':'2021-08-01T12:00:00'}|changes

def completion(r,row_id=0,end='2021-08-01T11:00:00',delay=0,flag='is_system_issue',duration=600):
    t = pd.Timestamp(end)
    return start(r,row_id,start=t-pd.Timedelta(seconds=duration),end=t,
        reported_at=t+pd.Timedelta(minutes=delay),**{k:int(k==flag) for k in FLAGS})

def ready(r):
    r.confirm_history_through(SOURCES['session_source']['end'])
    return r


def test_signed_current_and_delayed_assessment(current):
    out = warm(current)
    assert out['expectation']['prediction']['value']==-5
    assert out['monitoring']['status']=='unavailable'
    later = current.step(sample(current,6,current=-6))
    assert later['monitoring']['prediction']['value']==-5
    assert later['monitoring']['observation']['value']==-6
    assert later['monitoring']['timing']['forecast_issued_at']==out['expectation']['timing']['as_of']
    assert later['expectation']['prediction']['value']==-6


def test_derived_features_ignore_injected_values(current):
    current.bundle['name']='linear_trend'
    for i in range(6):
        row = sample(current,i,current=float(i),current_slope_05s=9999,truth=8888)
        before = deepcopy(row);out=current.step(row)
        assert row==before
    assert out['expectation']['prediction']['value']==pytest.approx(6.)

@pytest.mark.parametrize('key',['trial_id','source_id'])
@pytest.mark.parametrize('value',['wrong',None,np.array(['wrong'])])
def test_source_mismatch_does_not_mutate(current,key,value):
    warm(current);before=deepcopy(current.pending)
    assert current.step(sample(current,6,**{key:value}))['input_quality']=='source_mismatch'
    assert current.pending==before
    assert current.step(sample(current,6))['monitoring']['status']=='available'

@pytest.mark.parametrize('key',['current','voltage'])
@pytest.mark.parametrize('value',[None,True,'1',[1],np.nan,np.inf])
def test_invalid_measurements(current,key,value):
    warm(current)
    assert current.step(sample(current,6,**{key:value}))['expectation']['unavailable_reason']=='missing_input'
    assert current.step(sample(current,7))['expectation']['unavailable_reason']=='warmup'

@pytest.mark.parametrize('key',['current','voltage'])
@pytest.mark.parametrize('mode',['stale','future','inconsistent','missing_source'])
def test_source_freshness(current,key,mode):
    warm(current);row=sample(current,6)
    if mode in ('stale','future'):
        row[key+'_age_s']=.06 if mode=='stale' else -.01
        row[key+'_source_s']=row['time_s']-row[key+'_age_s']
    elif mode=='inconsistent': row[key+'_source_s']-=.01
    else: row.pop(key+'_source_s')
    assert current.step(row)['expectation']['unavailable_reason']=='stale_or_future_input'

@pytest.mark.parametrize('mode',['missing','bool','nan','offgrid','before','after','duplicate','reversed'])
def test_bad_clock_retains_high_water(current,mode):
    warm(current);last=current.features.last
    t=dict(missing=None,bool=True,nan=np.nan,offgrid=last+.15,before=current.binding['first_snapshot']-.1,
        after=current.binding['last_snapshot']+.1,duplicate=last,reversed=last-.1)[mode]
    assert current.step(sample(current,6,time_s=t))['input_quality'] in ('invalid_time','non_increasing_time')
    assert current.features.last==last and current.pending is None
    assert current.step(sample(current,6))['input_quality']=='warmup'


def test_episode_hysteresis_and_gap(current):
    warm(current)
    notices=[current.step(sample(current,i,current=v))['monitoring']['decision']['notification']
        for i,v in enumerate([-6,-7,-8,-9,-9,-9,-10,-11,-12],6)]
    assert notices==[False,False,True,False,False,False,False,False,True]
    out=current.step(sample(current,17))
    assert out['monitoring']['status']=='unavailable' and out['expectation']['unavailable_reason']=='warmup'

@pytest.mark.parametrize('bad',[[np.nan],[np.inf],[1,2],[[1]]])
def test_regression_failure_atomic(current,bad):
    warm(current)
    before=deepcopy((current.features.h,current.features.last,current.pending,current.episode))
    current.bundle.update(name='ridge_delta',model=Regression(bad))
    with pytest.raises(ChargingInferenceError): current.step(sample(current,6))
    assert (current.features.h,current.features.last,current.pending,current.episode)==before
    current.bundle['model']=Regression([0])
    assert current.step(sample(current,6))['expectation']['status']=='available'


def test_missing_feed_and_complete_empty_history(risk):
    assert risk.step(start(risk))['unavailable_reason']=='insufficient_data'
    out=ready(risk).step(start(risk))
    assert out['prediction']['value']==.1 and out['timing']['history_latest_end'] is None
    assert out['physical_failure_probability'] is None


def test_no_inference_before_calibration_end(risk):
    ready(risk)
    assert risk.step(start(risk,start='2021-06-30T23:59:59'))['unavailable_reason']=='invalid_time'
    assert risk.step(start(risk,start='2021-07-01T00:00:00'))['status']=='available'

@pytest.mark.parametrize('end,delay,known',[('2021-08-01T11:00:00',0,True),
    ('2021-08-01T12:00:00',0,False),('2021-08-01T12:01:00',0,False),
    ('2021-08-01T11:00:00',60,False),('2021-08-01T11:00:00',61,False)])
def test_strict_end_and_report_availability(risk,end,delay,known):
    risk.record_completion(completion(risk,end=end,delay=delay))
    assert ready(risk).step(start(risk))['prediction']['value']==pytest.approx(2/11 if known else .1)


def test_current_outcomes_and_history_injection_ignored(risk):
    row=start(risk,target30_rate_30d=.999,history_max_end_ns=999999,end='2022-01-01',target30=1)
    before=deepcopy(row)
    assert ready(risk).step(row)['prediction']['value']==.1 and row==before


def test_competing_outcome_and_long_technical(risk):
    risk.record_completion(completion(risk,flag='is_other_fault'))
    risk.record_completion(completion(risk,row_id=2,duration=3600))
    f=risk._features_at(pd.Timestamp(start(risk)['start']),start(risk))
    assert f['target30_rate_30d']==1/12 and f['technical_rate_30d']==2/12


def test_history_window_boundary(risk):
    risk.record_completion(completion(risk,end='2021-07-02T12:00:00'))
    row=start(risk);t=pd.Timestamp(row['start'])
    f=risk._features_at(t,row)
    assert f['target30_rate_30d']==2/11 and f['hours_since_previous_end']==720
    f=risk._features_at(t+pd.Timedelta(seconds=1),row)
    assert f['target30_rate_30d']==.1 and f['has_history']==1


def test_simultaneous_and_duplicate_sessions(risk):
    ready(risk)
    assert all(r['status']=='available' for r in risk.step_many([start(risk,1),start(risk,2)]))
    assert risk.step(start(risk,1))['unavailable_reason']=='non_increasing_time'
    assert risk.step(start(risk,3,start='2021-08-01T11:59:59'))['unavailable_reason']=='non_increasing_time'
    assert risk.step(start(risk,3))['status']=='available'

@pytest.mark.parametrize('changes',[{CAT[0]:'wrong'},{'row_id':True},{'row_id':-1},
    {'source_id':np.array(['x'])},{'start':None},{'start':'2021-08-01T12:00:00Z'},
    {'start':'2099-01-01'},{CAT[1]:None}])
def test_bad_risk_input_does_not_consume_row(risk,changes):
    ready(risk)
    assert risk.step(start(risk,**changes))['status']=='unavailable'
    assert risk.step(start(risk))['status']=='available'


def test_post_and_future_completion_isolation(risk):
    with pytest.raises(ValueError): risk.record_completion(completion(risk)|{CAT[0]:'wrong'})
    risk.record_completion(completion(risk,row_id=1,end='2021-08-01T12:10:00'))
    assert ready(risk).step(start(risk))['prediction']['value']==.1

@pytest.mark.parametrize('mode',['duplicate','flags','end_before','report_before','watermark'])
def test_invalid_completion_preserves_ledger(risk,mode):
    row=completion(risk)
    if mode=='duplicate': risk.record_completion(row)
    elif mode=='flags': row['is_other_fault']=1
    elif mode=='end_before': row['end']=row['start']-pd.Timedelta(seconds=1)
    elif mode=='report_before': row['reported_at']=row['end']-pd.Timedelta(seconds=1)
    else: ready(risk)
    before=risk._completed.copy()
    with pytest.raises(ValueError): risk.record_completion(row)
    assert risk._completed==before

@pytest.mark.parametrize('p',[np.nan,np.inf,-.1,1.1])
def test_bad_probability_atomic_batch(risk,p):
    ready(risk);risk.bundle.update(selected='logistic',model=Probability(p))
    with pytest.raises(ChargingInferenceError): risk.step_many([start(risk,1),start(risk,2)])
    assert not risk._issued and risk._last_start is None
    risk.bundle['model']=Probability(.2)
    assert all(r['status']=='available' for r in risk.step_many([start(risk,1),start(risk,2)]))


def test_class_order_and_calibrator(risk):
    ready(risk);bad=Probability(.2);bad.classes_=np.array([1,0]);risk.bundle['calibrator']=bad
    with pytest.raises(ChargingInferenceError): risk.step(start(risk))
    risk.bundle['calibrator']=Probability(.3)
    assert risk.step(start(risk))['prediction']['value']==.3


def test_batch_equals_single(risk):
    other=ChargingSessionRiskRuntime(risk.post_id,risk.bundle)
    rows=[start(risk,i) for i in range(1,5)]
    assert ready(risk).step_many(rows)==[ready(other).step(row) for row in rows]

@pytest.mark.parametrize('key,value',[('threshold',np.nan),('threshold',True),('train_prevalence',2),('features',[]),('protocol_sha256','wrong')])
def test_bad_risk_bundle(risk,key,value):
    with pytest.raises(ValueError): ChargingSessionRiskRuntime(risk.post_id,risk.bundle|{key:value})


def test_imports_do_not_create_results(tmp_path):
    component=ROOT/'components/charging';(tmp_path/'scripts').mkdir()
    for name in ('run_monitoring.py','prepare_session_risk.py','run_session_risk.py'):
        shutil.copy(component/'scripts'/name,tmp_path/'scripts'/name)
    for name in ('monitoring_protocol.json','session_risk_protocol.json'):
        shutil.copy(component/name,tmp_path/name)
    subprocess.run([sys.executable,'-c','import run_monitoring, prepare_session_risk, run_session_risk'],
        cwd=tmp_path/'scripts',check=True,capture_output=True)
    assert not (tmp_path/'results').exists()
