from pathlib import Path
import importlib.util
import hashlib
import json
import pytest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/audit_battery_v11_scientific_readiness.py'
spec=importlib.util.spec_from_file_location('source_gate',SCRIPT)
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)

def sample(tmp_path):
    base=tmp_path/audit.BASE;base.mkdir(parents=True)
    values=[('brand1',155,13,9,21,.873015873,.573,.7,13/168,30/198,True),
            ('brand2',31,2,7,9,.7746212,.669,9/16,2/33,16/49,False),
            ('brand3',84,7,3,6,.94261294,.473,6/9,7/91,9/100,False)]
    rows=[{'source':p,'policy':'all','evs':tn+fp+fn+tp,
           'TN':tn,'FP':fp,'FN':fn,'TP':tp,'auc':auc,'AP':ap,
           'recall':rec,'fpr':fpr,'prevalence':prev,'gates_met':gate}
          for p,tn,fp,fn,tp,auc,ap,rec,fpr,prev,gate in values]
    summary={'status':'NESTED_DEVELOPMENT_ONLY','source_evs':347,
             'primary_policy':'all','full_battery_ev_validation_passed':False,
             'independent_final_test':False,'all_profile_primary_gates_met':False,
             'results':rows}
    summary_path=base/'summary.json';summary_path.write_text(json.dumps(summary))
    (base/'EVIDENCE_SHA256.json').write_text(json.dumps({'summary.json':hashlib.sha256(summary_path.read_bytes()).hexdigest()}))
    return summary,base

def rewrite(summary,base):
    path=base/'summary.json';path.write_text(json.dumps(summary))
    (base/'EVIDENCE_SHA256.json').write_text(json.dumps({'summary.json':audit.sha256(path)}))

def test_three_original_profiles_bad_recall_block_externally_eligible_claim(tmp_path):
    sample(tmp_path)
    obj=audit.evaluate(tmp_path)
    assert obj['development_vehicle_count']==347
    assert obj['failed_profiles']==['brand2','brand3']
    assert obj['all_development_gates_met'] is False
    assert obj['external_physical_ev_validation_passed'] is False
    assert obj['independent_external_evs_scored']==0

def test_modified_evidence_detected_even_if_metric_is_plausible(tmp_path):
    summary,base=sample(tmp_path)
    summary['results'][1]['recall']=.70
    (base/'summary.json').write_text(json.dumps(summary))
    with pytest.raises(audit.ReadinessError,match='SHA256'):
        audit.evaluate(tmp_path)

def test_confusion_matrix_mismatch_is_rejected(tmp_path):
    summary,base=sample(tmp_path)
    summary['results'][1]['TP']+=1
    rewrite(summary,base)
    with pytest.raises(audit.ReadinessError,match='denominator'):
        audit.evaluate(tmp_path)

def test_tampered_ap_false_gate_rejected(tmp_path):
    summary,base=sample(tmp_path)
    summary['results'][0]['AP']=.01
    rewrite(summary,base)
    with pytest.raises(audit.ReadinessError,match='gates_met'):
        audit.evaluate(tmp_path)

def test_claim_of_external_validation_is_fail_closed(tmp_path):
    summary,base=sample(tmp_path)
    summary['independent_final_test']=True
    rewrite(summary,base)
    with pytest.raises(audit.ReadinessError,match='development-only'):
        audit.evaluate(tmp_path)

def test_duplicate_source_profile_rejected(tmp_path):
    summary,base=sample(tmp_path)
    summary['results'][2]['source']='brand2'
    rewrite(summary,base)
    with pytest.raises(audit.ReadinessError,match='inventory'):
        audit.evaluate(tmp_path)

def test_cli_failure_does_not_claim_external_pass(tmp_path,capsys):
    assert audit.main(['--repo',str(tmp_path)])==2
    record=json.loads(capsys.readouterr().out)
    assert record['status']=='BLOCKED_INVALID_FROZEN_EVIDENCE'
    assert record['external_physical_ev_validation_passed'] is False
