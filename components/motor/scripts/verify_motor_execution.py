"""Independent scientific/packaging checks; does not retrain or retune models."""
from pathlib import Path
import json,hashlib,sys
import numpy as np,pandas as pd
from sklearn.metrics import f1_score
from train_motor_models import prefix_features,BASE_B,FEATURES_B,build_b_samples

ROOT=Path(__file__).resolve().parents[1];MODELS=ROOT/'results/models'
def main():
    checks=[]
    def check(name,value):
        assert bool(value),name
        checks.append(dict(check=name,passed=True))
    core=pd.read_csv(MODELS/'execution_checks.csv');check('all_core_checks_pass',core.passed.eq(True).all())
    a=pd.read_csv(MODELS/'A_heldout_replay.csv');summary=pd.read_csv(MODELS/'A_by_regime.csv')
    for branch,g in a.groupby('branch'):
        w=(1/g.groupby('bearing_id').bearing_id.transform('size')).to_numpy()
        independent=float(f1_score(g.label,g.prediction,labels=[0,1],average='macro',sample_weight=w))
        stated=float(summary.query('branch == @branch and condition == "ALL"').macro_f1.iloc[0])
        check('A_independent_F1_'+branch,abs(independent-stated)<1e-12)
    raw=pd.read_csv(ROOT/'results/full_ingestion/pronostia_features.csv')
    saved=pd.read_csv(MODELS/'B_causal_samples.csv')
    # Independent vectorized feature construction checks the streaming formula.
    vector=[]
    for bearing,g in raw.groupby('bearing_id'):
        g=g.sort_values('elapsed_s').copy()
        for axis in ['horizontal','vertical']:
            y=np.log1p(g[axis+'_centered_rms'])
            for lag in [1,3,5]:g[f'{axis}_log_rms_lag{lag}']=y.shift(lag)
            g[axis+'_log_rms_slope50s']=(y-y.shift(5))/50
            g[axis+'_log_rms_std6']=y.rolling(6).std()
        good=(g.elapsed_s-g.elapsed_s.shift(5)).between(49.99,50.01)
        g['target_time_s']=g.elapsed_s+300
        target=np.log1p(g.set_index('elapsed_s').horizontal_centered_rms)
        g['target_log_rms']=g.target_time_s.map(target)
        vector.append(g.loc[good & g.target_log_rms.notna()])
    vector=pd.concat(vector).sort_values(['bearing_id','elapsed_s'])
    saved=saved.sort_values(['bearing_id','elapsed_s'])
    check('B_vectorized_rows_match_stream',len(vector)==len(saved))
    check('B_vectorized_features_match_stream',np.allclose(vector[FEATURES_B],saved[FEATURES_B],atol=1e-9,rtol=1e-9))
    check('B_vectorized_targets_match',np.allclose(vector.target_log_rms,saved.target_log_rms,atol=1e-12))
    g=raw[raw.bearing_id=='Bearing1_1'].copy();history=g.iloc[:40].to_dict('records')
    check('B_valid_history_accepted',prefix_features(history) is not None)
    for label,value in [('nonfinite',np.nan),('negative_rms',-1.)]:
        bad=[dict(r) for r in history];bad[-1]['horizontal_centered_rms']=value
        check('B_'+label+'_abstains',prefix_features(bad) is None)
    bad=[dict(r) for r in history];del bad[-1]['vertical_centered_rms']
    check('B_missing_channel_abstains',prefix_features(bad) is None)
    bad=[dict(r) for r in history];bad[-1]['elapsed_s']=bad[-2]['elapsed_s']
    check('B_duplicate_time_abstains',prefix_features(bad) is None)
    bad=[dict(r) for r in history];bad[-1]['elapsed_s']+=20
    check('B_gap_abstains',prefix_features(bad) is None)
    # Deliberately alter all future measured indicators. Past input vectors must
    # stay unchanged, while future evaluation targets are allowed to change.
    cut=float(g.iloc[100].elapsed_s);changed=raw.copy()
    mask=(changed.bearing_id=='Bearing1_1') & (changed.elapsed_s>cut)
    for col in BASE_B:changed.loc[mask,col]*=1.2
    future_changed=build_b_samples(changed)
    old=saved[(saved.bearing_id=='Bearing1_1')&(saved.elapsed_s<=cut)]
    new=future_changed[(future_changed.bearing_id=='Bearing1_1')&(future_changed.elapsed_s<=cut)]
    check('B_future_perturbation_does_not_change_past_inputs',np.allclose(old[FEATURES_B],new[FEATURES_B],atol=1e-12))
    predictions=pd.read_csv(MODELS/'B_heldout_forecasts.csv')
    independent_mae=predictions.assign(error=abs(predictions.true_log_rms-predictions.predicted_log_rms)).groupby('bearing_id').error.mean().mean()
    stated=json.loads((MODELS/'motor_execution_summary.json').read_text())
    check('B_independent_metric_matches',abs(independent_mae-stated['B']['mean_bearing_mae_log'])<1e-12)
    events=[json.loads(line) for line in (MODELS/'motor_events.jsonl').read_text().splitlines()]
    expected={'asset_id','source_id','asset_type','component','task','time_basis','as_of','target','horizon','horizon_unit','observed','estimate','unit','interval','data_quality','model','model_version','review','notification','recommendation','evidence_domain','fault_probability'}
    check('all_events_follow_shared_contract',all(set(e)==expected for e in events))
    check('all_motor_events_keep_failure_probability_null',all(e['fault_probability'] is None for e in events))
    battery=ROOT.parent/'healthcar_battery_execution/results/healthcar_battery_events.jsonl'
    if battery.exists():
        first=json.loads(battery.open().readline());check('motor_contract_matches_battery_contract',set(first)==expected)
    pd.DataFrame(checks).to_csv(MODELS/'independent_checks.csv',index=False)
    result=dict(core_checks=len(core),independent_checks=len(checks),total_passed=len(core)+len(checks),all_passed=True)
    (MODELS/'verification_summary.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
