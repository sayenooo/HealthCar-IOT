"""One-shot source-held-out transfer benchmark; no tuning on its test outcomes."""
from pathlib import Path
import json,hashlib,platform,time
import numpy as np,pandas as pd,joblib
from sklearn.ensemble import ExtraTreesClassifier
from develop_v4 import ROOT,SEED,metrics

RUN='20261022_brand3_external_transfer'
OUT=ROOT/'reports/experiments'/RUN

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    if (OUT/'summary.json').exists():raise RuntimeError('External outcomes are already disclosed; cannot reopen as a fresh test')
    protocol=ROOT/'protocols/external_transfer.json';ph=hashlib.sha256(protocol.read_bytes()).hexdigest()
    freeze=json.loads((ROOT/'protocols/external_transfer_freeze.json').read_text())
    assert freeze['script_sha256']==hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    assert freeze['protocol_sha256']==ph
    train=pd.read_csv(ROOT/'data/processed/brand1_vehicle_features.csv')
    external=pd.read_csv(ROOT/'data/processed/brand3_vehicle_features.csv')
    names=json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text())
    roles=pd.read_csv(ROOT/'data/splits/brand3_external_roles.csv')
    assert hashlib.sha256((ROOT/'data/splits/brand3_external_roles.csv').read_bytes()).hexdigest()==freeze['role_sha256']
    assert hashlib.sha256((ROOT/'data/processed/brand3_vehicle_features.csv').read_bytes()).hexdigest()==freeze['feature_sha256']
    assert not set(train.car)&set(external.car)
    assert len(roles)==len(external) and roles.car.nunique()==len(external)
    external=external.merge(roles[['car','role']],on='car',validate='one_to_one')
    cal=external[external.role=='calibration'];test=external[external.role=='external_test']
    assert not set(cal.car)&set(test.car)
    assert test.label.value_counts()[0]>=10 and test.label.value_counts()[1]>=3
    model=ExtraTreesClassifier(n_estimators=300,min_samples_leaf=2,max_features=.5,class_weight='balanced',n_jobs=1,random_state=SEED)
    model.fit(train[names],train.label)
    mdir=ROOT/'models'/RUN;mdir.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,mdir/'model.joblib')
    cal_score=model.predict_proba(cal[names])[:,1]
    threshold=float(np.quantile(cal_score[cal.label.to_numpy()==0],.9,method='linear'))
    locked=dict(model='extra_trees',threshold=threshold,threshold_rule='90th empirical linear quantile of 32 normal source-calibration EVs',training_source='NC2023 brand1',training_evs=len(train),calibration_source='NC2023 brand3',calibration_evs=len(cal),source_test_metrics_seen=False,protocol_sha256=ph,model_sha256=hashlib.sha256((mdir/'model.joblib').read_bytes()).hexdigest(),role_sha256=freeze['role_sha256'])
    (mdir/'selection_locked_before_test.json').write_text(json.dumps(locked,indent=2))
    pd.DataFrame(dict(car=cal.car,label=cal.label,score=cal_score)).to_csv(OUT/'calibration_scores.csv',index=False)
    # No feature or label from this group has been used to fit or calibrate.
    start=time.monotonic();score=model.predict_proba(test[names])[:,1];elapsed=time.monotonic()-start
    pred=(score>=threshold).astype(int);m=metrics(test.label,score,pred)
    per=pd.DataFrame(dict(car=test.car,label=test.label,score=score,threshold=threshold,predicted_anomaly=pred))
    per.to_csv(OUT/'test_predictions.csv',index=False)
    bcal=cal['q90__cell_voltage_spread__mean'].to_numpy();bs=test['q90__cell_voltage_spread__mean'].to_numpy()
    bt=float(np.quantile(bcal[cal.label.to_numpy()==0],.9,method='linear'))
    baseline=metrics(test.label,bs,(bs>=bt).astype(int))
    gates=dict(minimum_cohort=bool(sum(test.label==0)>=10 and sum(test.label==1)>=3),auc=bool(m['auc']>=.75),recall=bool(m['recall']>=.7),fpr=bool(m['fpr']<=.1),ap=bool(m['AP']>m['prevalence']))
    summary=dict(status='SOURCE_GROUP_TRANSFER_BENCHMARK_COMPLETE',source_benchmark_numeric_decision='PASS' if all(gates.values()) else 'FAIL',test_metrics=m,baseline_cell_spread=baseline,gates=gates,threshold=threshold,train_evs=len(train),source_calibration_evs=len(cal),external_test_evs=len(test),test_batch_inference_seconds=elapsed,full_battery_ev_validation_passed=False,production_enabled=False,final_integration_ready=False,physical_vin_cross_release_mapping_verified=False,temporal_fault_onset_verified=False,qualification='Untuned source-group test after model/threshold freeze; source-calibration vehicles are excluded from test. Anonymous identities across older releases cannot establish physical VIN independence. Vehicle-level retrospective label screening is not prospective live fault prognosis or battery-wide validation.',protocol_sha256=ph)
    assert hashlib.sha256(protocol.read_bytes()).hexdigest()==ph
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':main()
