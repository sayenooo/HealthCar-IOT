"""Posthoc diagnosis of frozen v11 scores; never fit, select or deploy a model.

--check regenerates all numeric audit artifacts in memory and compares them to
the committed output. Leave-one-calibration-EV-out results are influence probes,
not new validation scores or permission to remove calibration vehicles.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math

import numpy as np
import pandas as pd

from develop_profiles_v7 import cut, metrics
from develop_profiles_v9 import rank_candidates

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'reports/experiments/20261105_feature_augmentation_v11'
OUT = ROOT / 'reports/experiments/20261105_v11_error_audit'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    manifest = json.loads((BASE / 'EVIDENCE_SHA256.json').read_text())
    for name, digest in manifest.items():
        assert sha(BASE / name) == digest, name
    def read(name):
        return pd.read_csv(BASE / name, float_precision='round_trip')
    outer = read('outer_all.csv')
    selected = read('outer_selected.csv')
    inner = read('inner_predictions.csv')
    calibration = read('calibration.csv')
    choices = read('selection.csv')
    primary = selected[selected.policy == 'all'].copy()
    assert len(primary) == 347
    assert not primary.duplicated(['source', 'car']).any()
    methods = sorted(outer.method.unique())
    assert len(methods) == 6
    assert not outer.duplicated(['source', 'car', 'method']).any()
    votes = outer.pivot(index=['source', 'car', 'label', 'fold'],
                        columns='method', values='predicted_anomaly')
    assert votes.shape == (347, 6) and not votes.isna().any().any()
    votes = votes.reset_index()
    votes['candidate_detections'] = votes[methods].sum(axis=1)
    votes['any_candidate_alert'] = votes[methods].max(axis=1)
    votes['all_candidates_miss'] = (votes.label == 1) & (votes.candidate_detections == 0)
    car_rows = votes.merge(primary[['source', 'car', 'method', 'predicted_anomaly',
                                    'raw_score', 'threshold', 'score']],
                           on=['source', 'car'], validate='one_to_one')
    car_rows['primary_miss'] = (car_rows.label == 1) & (car_rows.predicted_anomaly == 0)
    car_rows['other_candidate_recovers_primary_miss'] = (
        car_rows.primary_miss & (car_rows.candidate_detections > 0))
    car_rows['recovering_candidates'] = car_rows.apply(
        lambda r: ';'.join(m for m in methods if r[m] == 1), axis=1)
    method_rows = []
    for (source, method), g in outer.groupby(['source', 'method']):
        m = metrics(g.label, g.score, g.predicted_anomaly)
        method_rows.append(dict(source=source, method=method,
            TP=m['TP'], FP=m['FP'], recall=m['recall'], fpr=m['fpr'],
            auc=m['auc'], AP=m['AP']))

    rankings, influence, fold_rows = [], [], []
    for (source, fold), g in primary.groupby(['source', 'fold']):
        local = inner[(inner.source == source) & (inner.fold == fold)]
        rank = rank_candidates(local).reset_index(drop=True)
        winner = rank.iloc[0]
        assert g.method.nunique() == 1 and g.iloc[0].method == winner.method
        for policy in ['all', 'old', 'response', 'combined']:
            candidates = rank if policy == 'all' else rank[rank.method.str.startswith(policy + '__')]
            choice = choices[(choices.source == source) & (choices.fold == fold) & (choices.policy == policy)]
            assert len(choice) == 1 and choice.iloc[0].method == candidates.iloc[0].method
        for i, row in rank.iterrows():
            rankings.append(dict(source=source, fold=int(fold), rank=i + 1,
                                 selected=(i == 0), **row.to_dict()))
        c = calibration[(calibration.source == source) & (calibration.fold == fold)
                        & (calibration.method == winner.method)]
        threshold = cut(c.score)
        assert (g.threshold == threshold).all()
        assert np.array_equal(g.predicted_anomaly, (g.raw_score > threshold).astype(int))
        alternatives = []
        for idx, removed in c.iterrows():
            t = cut(c.drop(idx).score)
            alternatives.append(t)
            decisions = (g.raw_score > t).astype(int)
            changed = g[decisions != g.predicted_anomaly]
            influence.append(dict(source=source, fold=int(fold), method=winner.method,
                removed_calibration_car=int(removed.car), calibration_n=len(c),
                original_threshold=threshold, diagnostic_threshold=t,
                changed_anomaly_cars=';'.join(map(str, changed.loc[changed.label == 1, 'car'])),
                changed_normal_cars=';'.join(map(str, changed.loc[changed.label == 0, 'car']))))
        sensitive = g[(g.raw_score > min(alternatives)) != (g.raw_score > max(alternatives))]
        # Include changes against the actual decision even if every LOO threshold agrees.
        sensitive = g[((g.raw_score > min(alternatives)) != g.predicted_anomaly.astype(bool)) |
                      ((g.raw_score > max(alternatives)) != g.predicted_anomaly.astype(bool)) |
                      g.index.isin(sensitive.index)]
        fold_rows.append(dict(source=source, fold=int(fold), method=winner.method,
            inner_feasible=bool(winner.feasible), inner_recall=float(winner.recall),
            inner_fpr=float(winner.fpr), outer_anomalies=int(g.label.sum()),
            outer_normals=int((g.label == 0).sum()),
            outer_TP=int(g.loc[g.label == 1, 'predicted_anomaly'].sum()),
            outer_FP=int(g.loc[g.label == 0, 'predicted_anomaly'].sum()),
            normal_calibration_n=len(c), threshold_order=math.ceil(.9 * (len(c) + 1)),
            original_threshold=threshold, diagnostic_threshold_min=min(alternatives),
            diagnostic_threshold_max=max(alternatives),
            sensitive_anomaly_cars=';'.join(map(str, sensitive.loc[sensitive.label == 1, 'car'])),
            sensitive_normal_cars=';'.join(map(str, sensitive.loc[sensitive.label == 0, 'car']))))

    profiles = []
    for source, g in car_rows.groupby('source'):
        positive = g[g.label == 1]
        normal = g[g.label == 0]
        folds = [x for x in fold_rows if x['source'] == source]
        tp = int(positive.predicted_anomaly.sum())
        any_tp = int(positive.any_candidate_alert.sum())
        profiles.append(dict(source=source, anomalies=len(positive), normals=len(normal),
            primary_TP=tp, primary_FP=int(normal.predicted_anomaly.sum()),
            required_TP=math.ceil(.7 * len(positive)),
            allowed_FP=math.floor(.1 * len(normal)),
            primary_missed_cars=positive.loc[positive.primary_miss, 'car'].astype(int).tolist(),
            all_six_missed_cars=positive.loc[positive.all_candidates_miss, 'car'].astype(int).tolist(),
            recoverable_by_existing_candidate_cars=positive.loc[
                positive.other_candidate_recovers_primary_miss, 'car'].astype(int).tolist(),
            descriptive_union_TP=any_tp,
            descriptive_union_FP=int(normal.any_candidate_alert.sum()),
            selection_only_recall_ceiling=any_tp / len(positive),
            primary_selection_counts=primary[primary.source == source].drop_duplicates('fold').method.value_counts().sort_index().to_dict(),
            inner_feasible_folds=sum(x['inner_feasible'] for x in folds),
            inner_recall_below_gate_folds=sum(x['inner_recall'] < .7 for x in folds),
            primary_loo_sensitive_anomaly_cars=sorted({int(c) for x in folds for c in x['sensitive_anomaly_cars'].split(';') if c}),
            primary_loo_sensitive_normal_cars=sorted({int(c) for x in folds for c in x['sensitive_normal_cars'].split(';') if c})))
    summary = dict(status='POSTHOC_DEVELOPMENT_DIAGNOSIS_ONLY',
        independent_final_test=False, full_battery_ev_validation_passed=False,
        models_retrained=False, production_policy_changed=False,
        input_manifest_sha256=sha(BASE / 'EVIDENCE_SHA256.json'),
        input_hashes=manifest,
        audit_dependencies={str(p.relative_to(ROOT)): sha(p) for p in [
            Path(__file__).resolve(), ROOT / 'scripts/develop_profiles_v7.py',
            ROOT / 'scripts/develop_profiles_v9.py']},
        profiles=profiles,
        limitations=[
            'All 347 EVs were previously exposed; this is posthoc descriptive analysis.',
            'The union is not a trained or accepted policy. Its recall bounds choosing one of these six frozen decisions, not future models or recalibration.',
            'LOO drops one normal calibration score while holding the fitted model fixed. It is not retraining, independent validation, or an approved threshold change.',
            'Inner feasibility in inherited v9 ranking excludes the recall gate; it must not be read as full acceptance.',
            'Small, overlapping folds do not supply independent replicates or a causal explanation for missed defects.',
            'Vehicle identifiers are scoped by source; no physical failure diagnosis can be inferred from model scores.'
        ])
    files = {'summary.json': json.dumps(summary, indent=2) + '\n'}
    for name, frame in [('vehicle_diagnosis.csv', car_rows),
                        ('fixed_candidate_metrics.csv', pd.DataFrame(method_rows)),
                        ('inner_rankings.csv', pd.DataFrame(rankings)),
                        ('selection_and_calibration.csv', pd.DataFrame(fold_rows)),
                        ('calibration_loo_influence.csv', pd.DataFrame(influence))]:
        files[name] = frame.to_csv(index=False)
    return files


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    files = build()
    if args.check:
        for name, content in files.items():
            assert (args.out / name).read_bytes() == content.encode(), name
        print(f'PASS: {len(files)} audit artifacts exactly reproduced; original v11 evidence hashes verified.')
    else:
        if args.out.exists() and any(args.out.iterdir()):
            raise RuntimeError('Refuse overwrite: choose an empty output directory')
        args.out.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (args.out / name).write_bytes(content.encode())
        print(files['summary.json'])


if __name__ == '__main__':
    main()
