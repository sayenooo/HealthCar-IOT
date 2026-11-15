import importlib.util
import json
from pathlib import Path
import pytest

SRC = Path(__file__).resolve().parents[1] / 'scripts/audit_healthcar_battery_ab_scope.py'
spec = importlib.util.spec_from_file_location('ab_evidence', SRC)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def write(repo, name, data):
    p=repo / 'components/battery/results' / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data), encoding='utf-8')

def fixture(tmp_path):
    mon={'trips':8, 'scored_windows':547, 'mae_v':1.4195573638895616,
         'electrical_ridge_mae_v':1.1426990397025711,
         'persistence_mae_v':1.999273274588663, 'notifications':6,
         'review_episodes':23,'checks_passed':32,'checks_total':32}
    nasa=[{'horizon':h,'cells':4,'test_samples':600,
          'pooled_model_mae_pp':v,'pooled_drift_mae_pp':d,
          'pooled_persistence_mae_pp':p} for h,v,d,p in
          [(1,.4687,.4687,.5659),(5,1.259,1.1436,1.5615),(10,1.646,1.5662,2.2872)]]
    calce=[{'horizon':h,'n':5600,'source_mae_pp':1.3,
            'online_mae_pp':1.2,'persistence_mae_pp':1.5} for h in (1,5,10)]
    execution={'monitoring':mon,'nasa_summary':nasa,'calce_summary':calce,
               'nasa_reproduction_passed':True,'calce_reproduction_passed':True}
    passports=[{'id':'BMW_PRIMARY','fault_labels':False,'vehicle_count':'not established independently; no cross-vehicle claim'},
               {'id':'NASA_SECONDARY','fault_labels':False,'primary_mat_reextraction':False},
               {'id':'CALCE_SECONDARY','fault_labels':False,'primary_xlsx_reextraction':False}]
    tasks=[{'id':'BAT-A'},{'id':'BAT-B'}]
    ledger={'status':'COMPLETE_RESEARCH_SCOPE',
            'items':[{'id':x} for x in ('C1','C2','C3','C4','C5','C6')],
            'explicitly_not_claimed':['validated EV fault diagnosis','SOH of the road BMW battery']}
    nc={'status':'NESTED_DEVELOPMENT_ONLY','source_evs':347,
        'independent_final_test':False,'full_battery_ev_validation_passed':False,
        'all_profile_primary_gates_met':False,
        'results':[{'policy':'all','source':p,'auc':a,'recall':r,'fpr':f,'AP':.50,
                    'prevalence':.1,'gates_met':g} for p,a,r,f,g in
                   [('brand1',.87,.7,.08,True),('brand2',.77,.56,.06,False),('brand3',.94,.66,.08,False)]]}
    for name, data in [('monitoring_summary.json',mon),('battery_execution_summary.json',execution),
                       ('dataset_passports.json',passports),('task_cards.json',tasks),
                       ('completion_ledger.json',ledger),('nasa_reproduction_check.json',{'passed':True}),
                       ('calce_reproduction_check.json',{'passed':True})]:
        write(tmp_path,name,data)
    path=tmp_path / m.NC;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(nc),encoding='utf-8')
    return tmp_path

def test_scoped_evidence_present_without_false_acceptance(tmp_path):
    repo=fixture(tmp_path); result=m.audit(repo)
    assert result['status']=='SAVED_BATTERY_A_B_EVIDENCE_AUDITED_NOT_EV_ACCEPTANCE'
    assert result['scoped_subplan_C1_C6_saved_as_complete'] is True
    assert result['whole_vehicle_battery_A_and_B_accepted'] is False
    assert result['whole_healthcar_G5_G6_accepted'] is False
    assert result['nc2023_physical_fault_development']['failing_primary_profiles']==['brand2','brand3']

def test_monitoring_selected_underperforms_best_baseline(tmp_path):
    result=m.audit(fixture(tmp_path))['road_battery_health_monitoring']
    assert result['selected_beats_best_saved_simple_baseline'] is False
    assert result['relative_error_change_vs_best_simple_pct']>20

def test_nasa_long_horizons_simple_baseline_better(tmp_path):
    result=m.audit(fixture(tmp_path))['laboratory_predictive_maintenance']
    assert [r['horizon_cycles'] for r in result['nasa_per_horizon']]==[1,5,10]
    assert [r['model_beats_best_saved_simple_baseline'] for r in result['nasa_per_horizon']]==[False,False,False]
    assert result['external_calce_reproduction_receipt_passed'] is True

def test_cross_file_disagreement_fails_closed(tmp_path):
    repo=fixture(tmp_path)
    p=repo / 'components/battery/results/monitoring_summary.json'
    j=json.loads(p.read_text());j['scored_windows']=999
    p.write_text(json.dumps(j))
    with pytest.raises(m.ScopeEvidenceError,match='execution receipt disagree'):
        m.audit(repo)

def test_fake_road_vehicle_identity_promotion_rejected(tmp_path):
    repo=fixture(tmp_path)
    p=repo/'components/battery/results/dataset_passports.json'
    j=json.loads(p.read_text());j[0]['vehicle_count']=8
    p.write_text(json.dumps(j))
    with pytest.raises(m.ScopeEvidenceError,match='physical identity'):
        m.audit(repo)

def test_fabricated_road_soh_from_lab_evidence_rejected(tmp_path):
    repo=fixture(tmp_path)
    p=repo/'components/battery/results/completion_ledger.json'
    j=json.loads(p.read_text());j['explicitly_not_claimed'].remove('SOH of the road BMW battery')
    p.write_text(json.dumps(j))
    with pytest.raises(m.ScopeEvidenceError,match='limitations'):
        m.audit(repo)

def test_claim_of_fully_validated_nc2023_blocked(tmp_path):
    repo=fixture(tmp_path)
    p=repo/m.NC;j=json.loads(p.read_text());j['full_battery_ev_validation_passed']=True
    p.write_text(json.dumps(j))
    with pytest.raises(m.ScopeEvidenceError,match='NC2023'):
        m.audit(repo)

def test_unavailable_evidence_cli_has_nonzero_and_no_pass(tmp_path,capsys):
    status=m.main(['--repo',str(tmp_path)])
    report=json.loads(capsys.readouterr().out)
    assert status==2
    assert report['whole_vehicle_battery_A_and_B_accepted'] is False
    assert report['status'].startswith('BLOCKED')
