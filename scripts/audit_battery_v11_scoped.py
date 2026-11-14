"""Recompute frozen v11 whole-EV development metrics; never certify external EV validation.

Uses saved pre-existing predictions only. No fitting, threshold selection, data downloads,
or modification of original files. Source domains remain separate.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V11 = (ROOT / 'components/battery/ev_validation/reports/experiments'
       / '20261105_feature_augmentation_v11')
PROFILES = ('brand1', 'brand2', 'brand3')
POLICIES = ('all', 'combined', 'old', 'response')
GATES = dict(auc_min=0.75, recall_min=0.70, fpr_max=0.10)
FIELDS = frozenset(('policy', 'source', 'fold', 'method', 'car', 'label',
                    'raw_score', 'score', 'threshold', 'predicted_anomaly'))


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def unit_float(value, field):
    x = float(value)
    if not math.isfinite(x) or x < 0 or x > 1:
        raise ValueError(f'Invalid {field}: score must be finite and within [0,1]')
    return x


def binary(value, field):
    if str(value) not in ('0', '1'):
        raise ValueError(f'Invalid binary {field}')
    return int(value)


def ranking_metrics(rows):
    """Exact tied-score ROC-AUC and average precision at the EV level."""
    seq = sorted(((x['score'], x['label']) for x in rows), reverse=True)
    pos = sum(label for _, label in seq)
    neg = len(seq) - pos
    if not pos or not neg:
        raise ValueError('Both independent EV outcome classes required per profile')
    tp = fp = prev_tp = prev_fp = 0
    auc = ap = 0.0
    i = 0
    while i < len(seq):
        j = i
        score = seq[i][0]
        while j < len(seq) and seq[j][0] == score:
            tp += seq[j][1]
            fp += 1 - seq[j][1]
            j += 1
        auc += (fp - prev_fp) * (tp + prev_tp) / (2 * pos * neg)
        ap += (tp - prev_tp) / pos * tp / (tp + fp)
        prev_tp, prev_fp, i = tp, fp, j
    return auc, ap


def summarize_group(rows):
    tn = fp = fn = tp = 0
    for row in rows:
        if row['label']:
            if row['predicted_anomaly']:
                tp += 1
            else:
                fn += 1
        elif row['predicted_anomaly']:
            fp += 1
        else:
            tn += 1
    if not tp + fn or not tn + fp:
        raise ValueError('Each profile must contain at least one anomaly and one normal EV')
    auc, ap = ranking_metrics(rows)
    recall, fpr = tp / (tp + fn), fp / (fp + tn)
    prevalence = (tp + fn) / len(rows)
    passed = (auc >= GATES['auc_min'] and recall >= GATES['recall_min']
              and fpr <= GATES['fpr_max'] and ap > prevalence)
    return dict(evs=len(rows), TN=tn, FP=fp, FN=fn, TP=tp, recall=recall,
                fpr=fpr, auc=auc, AP=ap, prevalence=prevalence, gates_met=passed)


def audit_v11(csv_file, summary_file):
    source_path, summary_path = Path(csv_file), Path(summary_file)
    if any(p.is_symlink() or not p.is_file() for p in (source_path, summary_path)):
        raise ValueError('Missing or unsafe saved v11 development evidence')
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    if (summary.get('status') != 'NESTED_DEVELOPMENT_ONLY'
            or summary.get('independent_final_test') is not False
            or summary.get('full_battery_ev_validation_passed') is not False
            or summary.get('source_evs') != 347
            or summary.get('primary_policy') != 'all'):
        raise ValueError('Frozen v11 development-only scope changed')
    groups = defaultdict(list)
    label_by_id = {}
    ids_by_policy = defaultdict(set)
    with source_path.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        if set(reader.fieldnames or ()) != FIELDS:
            raise ValueError('Frozen v11 CSV schema changed')
        for r in reader:
            policy, profile = r['policy'], r['source']
            if policy not in POLICIES or profile not in PROFILES:
                raise ValueError('Unexpected policy or vehicle profile')
            uid = (profile, r['car'])
            if not r['car'].strip() or not r['method'].strip():
                raise ValueError('Missing vehicle identity/method')
            label = binary(r['label'], 'label')
            pred = binary(r['predicted_anomaly'], 'predicted_anomaly')
            raw = unit_float(r['raw_score'], 'raw_score')
            rank = unit_float(r['score'], 'rank_score')
            threshold = unit_float(r['threshold'], 'threshold')
            if pred != int(raw > threshold):
                raise ValueError('Saved decision disagrees with frozen raw threshold')
            if uid in ids_by_policy[policy]:
                raise ValueError('Duplicate whole-EV identity within policy')
            ids_by_policy[policy].add(uid)
            if uid in label_by_id and label_by_id[uid] != label:
                raise ValueError('Vehicle label changed between policies')
            label_by_id[uid] = label
            groups[(profile, policy)].append(dict(label=label, score=rank,
                                                   predicted_anomaly=pred))
    expected_policies = set(POLICIES)
    if set(ids_by_policy) != expected_policies or any(
        v != ids_by_policy['all'] for v in ids_by_policy.values()
    ) or len(ids_by_policy['all']) != 347:
        raise ValueError('Not exactly 347 whole vehicles for each policy')
    if set(groups) != {(p, q) for p in PROFILES for q in POLICIES}:
        raise ValueError('Missing profile or predeclared policy')
    reported = {(r['source'], r['policy']): r for r in summary.get('results', [])}
    if set(reported) != set(groups) or len(summary['results']) != len(groups):
        raise ValueError('Frozen v11 summary profile/policy index changed')
    results = []
    for (profile, policy), group in sorted(groups.items()):
        actual, saved = summarize_group(group), reported[(profile, policy)]
        for key in ('evs', 'TN', 'FP', 'FN', 'TP', 'gates_met'):
            if actual[key] != saved[key]:
                raise ValueError(f'Development evidence count/gate mismatch: {profile}/{policy}/{key}')
        for key in ('recall', 'fpr', 'auc', 'AP', 'prevalence'):
            if not math.isclose(actual[key], saved[key], abs_tol=1e-10, rel_tol=0):
                raise ValueError(f'Development evidence metric mismatch: {profile}/{policy}/{key}')
        results.append(dict(profile=profile, policy=policy, **actual))
    primary = [r for r in results if r['policy'] == 'all']
    if (summary.get('all_profile_primary_gates_met') is not False
            or all(x['gates_met'] for x in primary)):
        raise ValueError('Frozen v11 was improperly promoted to full development acceptance')
    return dict(status='DEVELOPMENT_AUDIT_PASSED_EXTERNAL_EV_VALIDATION_OPEN',
                development_v11_verified=True,
                independent_external_ev_test_performed=False,
                full_battery_ev_validation_passed=False,
                original_source_evs=347,
                profile_count=3,
                saved_policy_count=4,
                audit_source_sha256=sha256(source_path),
                audit_summary_sha256=sha256(summary_path),
                primary_policy='all',
                primary_results=primary,
                external_blockers=[
                    'All 347 NC2023 EVs are exposed development subjects; cannot reuse as unseen independent test.',
                    'brand2 and brand3 primary recall below 70%; no posthoc policy substitution.',
                    'No compatible new physically distinct EV cohort with verified channel/label/identity mapping.',
                    'No frozen final all-profile inference artifact evaluated on an independent EV cohort.',
                ],
                scope='Source-separated retrospective whole-EV development screening only; no fault onset or EV failure prognosis.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--predictions', type=Path, default=V11 / 'outer_selected.csv')
    parser.add_argument('--summary', type=Path, default=V11 / 'summary.json')
    parser.add_argument('--report', type=Path, help='Optional NEW report file; never overwrites outputs')
    args = parser.parse_args(argv)
    result = audit_v11(args.predictions, args.summary)
    output = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    if args.report:
        if args.report.is_symlink() or args.report.exists():
            parser.error('Report path must be a new non-symlink file')
        with args.report.open('x', encoding='utf-8', newline='\n') as f:
            f.write(output)
    print(output, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
