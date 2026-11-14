"""Adversarial safety tests for the frozen retrospective Battery EV audit."""
import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_battery_v11_scoped import audit_v11, summarize_group, PROFILES, POLICIES


def fixture(tmp_path):
    rows = []
    sizes = dict(brand1=198, brand2=49, brand3=100)
    positives = dict(brand1=30, brand2=16, brand3=9)
    detect = dict(brand1=21, brand2=9, brand3=6)
    for profile in PROFILES:
        for policy in POLICIES:
            for i in range(sizes[profile]):
                label = int(i < positives[profile])
                predicted = int(i < detect[profile])
                rows.append(dict(policy=policy, source=profile, fold='0', method='fixed',
                                 car=str(i), label=str(label), raw_score='0.8' if predicted else '0.1',
                                 score='0.8' if predicted else '0.1', threshold='0.5',
                                 predicted_anomaly=str(predicted)))
    csv_path = tmp_path/'outer_selected.csv'
    with csv_path.open('w', newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    saved=[]
    for p in PROFILES:
        for q in POLICIES:
            group=[dict(label=int(r['label']),score=float(r['score']),
                        predicted_anomaly=int(r['predicted_anomaly'])) for r in rows
                   if r['source']==p and r['policy']==q]
            saved.append(dict(source=p,policy=q,**summarize_group(group)))
    summary_path=tmp_path/'summary.json'
    summary=dict(status='NESTED_DEVELOPMENT_ONLY', independent_final_test=False,
                 full_battery_ev_validation_passed=False,source_evs=347,
                 primary_policy='all',all_profile_primary_gates_met=False,results=saved)
    summary_path.write_text(json.dumps(summary))
    return csv_path,summary_path,rows,summary


def test_complete_saved_development_audit_cannot_claim_external_pass(tmp_path):
    csv_path,summary_path,_,_=fixture(tmp_path)
    report=audit_v11(csv_path,summary_path)
    assert report['development_v11_verified'] is True
    assert report['independent_external_ev_test_performed'] is False
    assert report['full_battery_ev_validation_passed'] is False
    assert report['original_source_evs']==347
    assert len(report['primary_results'])==3


def test_exposed_development_cannot_be_rebranded_as_external(tmp_path):
    csv_path,summary_path,rows,s=fixture(tmp_path)
    s['independent_final_test']=True
    summary_path.write_text(json.dumps(s))
    with pytest.raises(ValueError,match='development-only'):
        audit_v11(csv_path,summary_path)


def test_duplicate_physical_ev_rejected(tmp_path):
    csv_path,summary_path,rows,_=fixture(tmp_path)
    rows[1]['car']=rows[0]['car']
    with csv_path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError,match='Duplicate whole-EV'):
        audit_v11(csv_path,summary_path)


def test_changed_model_decision_rejected(tmp_path):
    csv_path,summary_path,rows,_=fixture(tmp_path)
    rows[0]['predicted_anomaly']='0'
    with csv_path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError,match='threshold'):
        audit_v11(csv_path,summary_path)


def test_changed_label_across_policies_rejected(tmp_path):
    csv_path,summary_path,rows,_=fixture(tmp_path)
    changed=next(r for r in rows if r['source']=='brand2' and r['policy']=='old' and r['car']=='0')
    changed['label']='0'
    with csv_path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError,match='label changed'):
        audit_v11(csv_path,summary_path)


def test_missing_vehicle_fails(tmp_path):
    csv_path,summary_path,rows,_=fixture(tmp_path)
    rows.pop()
    with csv_path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError,match='347 whole vehicles'):
        audit_v11(csv_path,summary_path)


def test_saved_metrics_mismatch_fails(tmp_path):
    csv_path,summary_path,rows,s=fixture(tmp_path)
    s['results'][0]['recall']+=0.1
    summary_path.write_text(json.dumps(s))
    with pytest.raises(ValueError,match='metric mismatch'):
        audit_v11(csv_path,summary_path)


def test_nan_scores_fail(tmp_path):
    csv_path,summary_path,rows,_=fixture(tmp_path)
    rows[0]['score']='nan'
    with csv_path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    with pytest.raises(ValueError,match='Invalid rank_score'):
        audit_v11(csv_path,summary_path)
