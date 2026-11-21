"""Read-only integrity and role/decision audit of a completed v13 experiment."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, average_precision_score

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / 'components/battery/ev_validation'
sys.path.insert(0, str(ROOT / 'scripts'))
from develop_profiles_v9 import rank_candidates


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(out, cache=None):
    out = Path(out)
    summary = json.loads((out / 'summary.json').read_text())
    manifest = json.loads((out / 'SHA256.json').read_text())
    for name, digest in manifest.items():
        require(Path(name).name == name, 'Invalid manifest path')
        require(hashlib.sha256((out / name).read_bytes()).hexdigest() == digest, 'Artifact changed: ' + name)
    protocol = json.loads((out / 'protocol.json').read_text())
    for name, digest in protocol['sha256'].items():
        require(hashlib.sha256((REPO / name).read_bytes()).hexdigest() == digest, 'Input changed: ' + name)
    roles = pd.read_csv(out / 'roles.csv', float_precision='round_trip')
    inner = pd.read_csv(out / 'inner_predictions.csv', float_precision='round_trip')
    outer = pd.read_csv(out / 'outer_all.csv', float_precision='round_trip')
    selected = pd.read_csv(out / 'outer_selected.csv', float_precision='round_trip')
    calibration = pd.read_csv(out / 'calibration.csv', float_precision='round_trip')
    choices = pd.read_csv(out / 'selection.csv', float_precision='round_trip')
    require(len(selected) == 149 and not selected.duplicated(['source', 'car']).any(), 'Wrong selected denominator')
    require(len(outer) == 149*6, 'Missing candidate predictions')
    label_maps = {s: pd.read_csv(ROOT / f'data/processed/{s}_vehicle_features.csv').set_index('car').label
                  for s in ('brand2', 'brand3')}
    for (source, fold, inner_id), g in roles.groupby(['source', 'fold', 'inner']):
        sets = {r: set(q.car) for r, q in g.groupby('role')}
        require(set(sets) == {'fit', 'calibration', 'evaluation'}, 'Missing role')
        require(not g.car.duplicated().any(), 'Role overlap or duplicate')
        require((label_maps[source].loc[list(sets['calibration'])] == 0).all(), 'Fault in calibration')
        if inner_id != -1:
            outer_ids = set(roles.loc[(roles.source == source) & (roles.fold == fold) &
                                      (roles.inner == -1) & (roles.role == 'evaluation'), 'car'])
            require(not set(g.car) & outer_ids, 'Outer EV entered inner fit/calibration/validation')
        else:
            require(set(g.car) == set(label_maps[source].index), 'Outer roles lost EVs')
    checked = 0
    for predictions in (inner, outer.assign(inner=-1)):
        for (source, fold, inner_id, method), g in predictions.groupby(['source', 'fold', 'inner', 'method']):
            r = roles[(roles.source == source) & (roles.fold == fold) & (roles.inner == inner_id)]
            require(set(g.car) == set(r.loc[r.role == 'evaluation', 'car']), 'Prediction role mismatch')
            require(not g.car.duplicated().any(), 'Duplicate prediction')
            cs = calibration[(calibration.source == source) & (calibration.fold == fold) &
                             (calibration.inner == inner_id) & (calibration.method == method)]
            require(set(cs.car) == set(r.loc[r.role == 'calibration', 'car']), 'Calibration role mismatch')
            require(not cs.car.duplicated().any(), 'Duplicate calibration')
            threshold = np.sort(cs.score)[math.ceil((len(cs)+1)*.9)-1]
            require(np.allclose(g.threshold, threshold, atol=1e-14, rtol=1e-14), 'Threshold changed')
            require(np.array_equal(g.label.to_numpy(), label_maps[source].loc[g.car].to_numpy()), 'Labels changed')
            delta = g.raw_score.to_numpy() - threshold
            # CSV decimal roundtrip may alter a boundary score by one ulp; the declared
            # abstention band protects guarded decisions. Do not assert raw strict parity.
            boundary = np.abs(delta) <= 1e-12 + 1e-12*abs(threshold)
            require(np.array_equal(g.abstained, boundary), 'Abstention changed')
            require(np.array_equal(g.predicted_anomaly, (delta > 0) & ~boundary), 'Decision changed')
            tail_scores = np.array([1-(1+np.sum(cs.score.to_numpy() >= value))/(len(cs)+1) for value in g.raw_score])
            require(np.allclose(g.score, tail_scores, atol=1e-14, rtol=0), 'Calibration-tail rank changed')
            checked += len(g)
    for (source, fold), q in inner.groupby(['source', 'fold']):
        q = q.copy(); q['score'] = q.raw_score
        winner = rank_candidates(q).iloc[0].method
        c = choices[(choices.source == source) & (choices.fold == fold) & choices.selected]
        require(len(c) == 1 and c.iloc[0].method == winner, 'Winner not selected by inner data')
        expected = outer[(outer.source == source) & (outer.fold == fold) & (outer.method == winner)].sort_values('car')
        actual = selected[(selected.source == source) & (selected.fold == fold)].sort_values('car')
        require(expected.reset_index(drop=True).equals(actual.reset_index(drop=True)), 'Selected predictions changed')
    for result in summary['results']:
        g = selected[selected.source == result['source']]
        require(len(g) == len(label_maps[result['source']]), 'Profile denominator changed')
        metrics = dict(auc=roc_auc_score(g.label, g.score), AP=average_precision_score(g.label, g.score),
                       recall=g.loc[g.label == 1, 'predicted_anomaly'].mean(),
                       fpr=g.loc[g.label == 0, 'predicted_anomaly'].mean())
        for key, value in metrics.items():
            require(abs(result[key]-value) < 1e-12, 'Metric mismatch: ' + key)
    require(summary['battery_ev_validation_passed'] is False and summary['independent_external_evs'] == 0,
            'False external validation claim')
    require(summary['v11_candidates_replaced'] is False and summary['g5_passed'] is False and summary['g6_passed'] is False,
            'False release claim')
    limits_checked = audit_limits(out, roles, label_maps, cache)
    return dict(limits_recomputed_from_raw=limits_checked, status='AUDIT_PASS', selected_evs=149, candidate_prediction_rows_checked=checked,
                role_groups_checked=int(roles.groupby(['source', 'fold', 'inner']).ngroups),
                independent_validation_passed=False)


def audit_limits(out, roles, label_maps, cache):
    from battery_v13_transients import load_cache
    records=json.loads((out/'fitted_limits.json').read_text())
    require(len(records)==40, 'Missing fitted normal limits')
    q99={}
    if cache is not None:
        for source, labels in label_maps.items():
            cars, spreads, _=load_cache(Path(cache)/source,source,labels.index)
            q99[source]={int(c):np.quantile(np.asarray(spreads[cars==c]).reshape(-1,2),.99,axis=0) for c in labels.index}
    seen=set()
    for row in records:
        s,fold,inner=row['source'],row['fold'],row['inner']
        key=(s,fold,inner);require(key not in seen,'Duplicate fitted limit');seen.add(key)
        r=roles[(roles.source==s)&(roles.fold==fold)&(roles.inner==inner)&(roles.role=='fit')]
        normal=sorted(int(c) for c in r.car if label_maps[s].loc[c]==0)
        require(normal==row['normal_fit_ids'],'Normal-limit FIT membership mismatch')
        if cache is not None:
            expected=np.median(np.stack([q99[s][c] for c in normal]),axis=0)
            actual=[row['voltage_spread_limit'],row['temperature_spread_limit']]
            require(np.allclose(expected,actual,atol=1e-12,rtol=1e-12),'Normal limits not reproduced from FIT raw signals')
    return len(records) if cache is not None else 0


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--out', required=True, type=Path); p.add_argument('--cache', type=Path)
    args=p.parse_args(); print(json.dumps(audit(args.out,args.cache), indent=2))
