"""Read-only HealthCar Battery A/B scope audit from saved repository evidence.

Never executes model binaries, downloads data or upgrades research evidence
into independent EV fault or production acceptance. Exit 0 means the saved
records are internally consistent, NOT that raw sources were rerun.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path

BAT = Path('components/battery')
NC = BAT / 'ev_validation/reports/experiments/20261105_feature_augmentation_v11/summary.json'
HOR = (1, 5, 10)

class ScopeEvidenceError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise ScopeEvidenceError(message)


def read(root, relative):
    path = root / relative
    need(path.is_file() and not path.is_symlink() and
         0 < path.stat().st_size < 1024 * 1024,
         'missing, linked, or oversized scoped evidence: ' + str(relative))
    value = json.loads(path.read_text(encoding='utf-8'))
    return value


def finite_number(obj, name):
    value = obj.get(name)
    need(type(value) in (int, float) and math.isfinite(value) and value >= 0,
         'invalid nonnegative metric: ' + name)
    return float(value)


def audit(root):
    root = Path(root)
    monitoring = read(root, BAT / 'results/monitoring_summary.json')
    execution = read(root, BAT / 'results/battery_execution_summary.json')
    passports = read(root, BAT / 'results/dataset_passports.json')
    tasks = read(root, BAT / 'results/task_cards.json')
    ledger = read(root, BAT / 'results/completion_ledger.json')
    nasa_check = read(root, BAT / 'results/nasa_reproduction_check.json')
    calce_check = read(root, BAT / 'results/calce_reproduction_check.json')
    nc = read(root, NC)

    need(isinstance(tasks, list) and {x.get('id') for x in tasks} == {'BAT-A', 'BAT-B'},
         'original two Battery task cards missing')
    need(isinstance(passports, list) and
         {x.get('id') for x in passports} == {'BMW_PRIMARY', 'NASA_SECONDARY', 'CALCE_SECONDARY'},
         'original source passport inventory incomplete')
    sources = {x['id']: x for x in passports}
    need(all(x.get('fault_labels') is False for x in sources.values()),
         'original sources unexpectedly claim diagnosed fault labels')
    need(sources['BMW_PRIMARY'].get('vehicle_count') ==
         'not established independently; no cross-vehicle claim',
         'road BMW physical identity unexpectedly promoted')
    need(sources['NASA_SECONDARY'].get('primary_mat_reextraction') is False and
         sources['CALCE_SECONDARY'].get('primary_xlsx_reextraction') is False,
         'original secondary capacity provenance changed')
    need(isinstance(ledger, dict) and ledger.get('status') == 'COMPLETE_RESEARCH_SCOPE'
         and {x.get('id') for x in ledger.get('items', [])} ==
         {'C1', 'C2', 'C3', 'C4', 'C5', 'C6'},
         'research completion ledger altered')
    need(isinstance(ledger.get('explicitly_not_claimed'), list) and
         'validated EV fault diagnosis' in ledger['explicitly_not_claimed'] and
         'SOH of the road BMW battery' in ledger['explicitly_not_claimed'],
         'original scientific limitations removed')
    need(isinstance(execution.get('monitoring'), dict),
         'monitoring execution receipt absent')
    for name in ('trips', 'scored_windows', 'mae_v', 'electrical_ridge_mae_v',
                 'notifications', 'review_episodes', 'checks_passed', 'checks_total'):
        need(monitoring.get(name) == execution['monitoring'].get(name),
             'monitoring summary and execution receipt disagree: ' + name)
    need(monitoring.get('trips') == 8 and
         monitoring.get('scored_windows') == 547 and
         monitoring.get('checks_passed') == monitoring.get('checks_total'),
         'original road monitoring study count or checks changed')
    selected_a = finite_number(monitoring, 'mae_v')
    electrical = finite_number(monitoring, 'electrical_ridge_mae_v')
    persistent = finite_number(monitoring, 'persistence_mae_v')
    simple_best = min(electrical, persistent)
    need(simple_best > 0, 'invalid monitoring baseline')
    monitoring_evidence = {
        'scope': 'eight source road trips, physical EV count unverified',
        'task': 'completed-window BMW pack-voltage residual review',
        'measured_unit': 'V',
        'source_trips': monitoring['trips'],
        'scored_windows': monitoring['scored_windows'],
        'selected_mae_v': selected_a,
        'best_saved_simple_baseline_mae_v': simple_best,
        'selected_beats_best_saved_simple_baseline': selected_a < simple_best,
        'relative_error_change_vs_best_simple_pct': 100 * (selected_a / simple_best - 1),
        'source_reexecution_performed_by_this_audit': False,
        'real_ev_fault_label_validation': False,
        'scientific_decision': 'SCOPED_RESEARCH_ONLY_NOT_FAULT_VALIDATED',
    }
    need(nasa_check.get('passed') is True and calce_check.get('passed') is True and
         execution.get('nasa_reproduction_passed') is True and
         execution.get('calce_reproduction_passed') is True,
         'laboratory saved reproduction gate not confirmed')
    nasa = execution.get('nasa_summary')
    calce = execution.get('calce_summary')
    need(isinstance(nasa, list) and isinstance(calce, list) and
         {r.get('horizon') for r in nasa} == set(HOR) and
         {r.get('horizon') for r in calce} == set(HOR) and
         len(nasa) == len(calce) == len(HOR),
         'expected NASA/CALCE forecast horizon evidence absent')
    per_horizon = []
    for record in sorted(nasa, key=lambda r:r['horizon']):
        need(record.get('cells') == 4 and record.get('test_samples', 0) > 0,
             'original NASA laboratory cells or test count changed')
        target = finite_number(record, 'pooled_model_mae_pp')
        drift = finite_number(record, 'pooled_drift_mae_pp')
        persistence = finite_number(record, 'pooled_persistence_mae_pp')
        best = min(drift, persistence)
        per_horizon.append({
            'horizon_cycles':record['horizon'], 'lab_cell_count':4,
            'model_pooled_mae_pp':target,
            'best_saved_simple_baseline_mae_pp':best,
            'model_beats_best_saved_simple_baseline':target < best,
            'model_equal_to_best_simple_baseline':math.isclose(target, best, rel_tol=1e-12, abs_tol=1e-12),
        })
    for record in calce:
        need(record.get('n', 0) > 0, 'external CALCE laboratory row count invalid')
        for col in ('source_mae_pp', 'online_mae_pp', 'persistence_mae_pp'):
            finite_number(record, col)
    capacity_evidence = {
        'task':'laboratory relative SOH forecast (not EV pack SOH)',
        'source':'NASA four laboratory cells; CALCE separate six laboratory cells',
        'source_primary_mat_reextracted':False,
        'external_primary_xlsx_reextracted':False,
        'external_calce_reproduction_receipt_passed':True,
        'nasa_per_horizon':per_horizon,
        'scientific_decision':'SCOPED_LAB_RESEARCH_ONLY_NOT_EV_PACK_SOH',
    }
    need(nc.get('status') == 'NESTED_DEVELOPMENT_ONLY' and
         nc.get('source_evs') == 347 and
         nc.get('full_battery_ev_validation_passed') is False and
         nc.get('independent_final_test') is False and
         nc.get('all_profile_primary_gates_met') is False,
         'NC2023 saved research development limitations missing')
    fault_rows = [r for r in nc.get('results', []) if r.get('policy') == 'all']
    need({r.get('source') for r in fault_rows} == {'brand1','brand2','brand3'}
         and len(fault_rows) == 3,
         'NC2023 source-profile results incomplete')
    for row in fault_rows:
        gate = row.get('gates_met')
        need(type(gate) is bool and gate is
             (row['auc'] >= .75 and row['recall'] >= .7 - 1e-12 and
              row['fpr'] <= .1 and row['AP'] > row['prevalence']),
             'NC2023 frozen gate inconsistency')
    return {
        'status':'SAVED_BATTERY_A_B_EVIDENCE_AUDITED_NOT_EV_ACCEPTANCE',
        'scoped_subplan_C1_C6_saved_as_complete':True,
        'road_battery_health_monitoring':monitoring_evidence,
        'laboratory_predictive_maintenance':capacity_evidence,
        'nc2023_physical_fault_development':{
            'previously_exposed_development_evs':347,
            'failing_primary_profiles': sorted(r['source'] for r in fault_rows if not r['gates_met']),
            'independent_test_passed':False,
        },
        'primary_raw_source_revalidated_by_this_audit':False,
        'whole_vehicle_battery_A_and_B_accepted':False,
        'whole_healthcar_G5_G6_accepted':False,
    }


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    args=p.parse_args(argv)
    try:
        report=audit(args.repo)
        status=0
    except (ScopeEvidenceError, ValueError, TypeError, OSError, KeyError) as exc:
        report={
            'status':'BLOCKED_INCONSISTENT_SAVED_BATTERY_EVIDENCE',
            'reason':str(exc)[:240] if type(exc) is ScopeEvidenceError else None,
            'whole_vehicle_battery_A_and_B_accepted':False,
        }
        status=2
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return status

if __name__=='__main__':
    raise SystemExit(main())
