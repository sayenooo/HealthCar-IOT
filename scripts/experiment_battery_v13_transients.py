"""Frozen six-candidate nested experiment on brand2/brand3 raw transient features."""
import argparse
import json
from pathlib import Path
import platform
import sys

import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import StratifiedKFold

from battery_v13_transients import ROOT, REPO, NAMES, TransientFeatures, extract, load_cache, sha
from experiment_battery_v12_pooled import decision
sys.path.insert(0, str(ROOT/'scripts'))
from develop_profiles_v7 import roles, cut, metrics, SEED
from develop_profiles_v9 import rank_candidates
from feature_augmentation_v11 import estimator

SOURCES = ('brand2', 'brand3')
METHODS = tuple(g+'__'+m for g in ('old', 'transient', 'combined') for m in ('et', 'logistic'))
PROTOCOL = REPO/'docs/battery_v13_transient_protocol_20261121.json'


def verify(protocol):
    for path, digest in protocol['sha256'].items():
        if sha(REPO/path) != digest:
            raise ValueError('Frozen input changed: '+path)


def check_groups(groups):
    ids = [set(frame.car) for frame in groups.values()]
    if any(ids[i] & ids[j] for i in range(len(ids)) for j in range(i)):
        raise ValueError('EV role leakage')
    if not (groups['calibration'].label == 0).all():
        raise ValueError('Fault in normal-only calibration')


def evaluate(data, old, builder, fit, cal, evaluation):
    check_groups(dict(fit=fit, calibration=cal, evaluation=evaluation))
    transient, limits = builder.features(set(fit.loc[fit.label == 0, 'car']))
    views = dict(old=old, transient=transient, combined=np.column_stack([old, transient]))
    rows, calibration = [], []
    for method in METHODS:
        x = views[method.split('__')[0]]
        model = estimator(method).fit(x[fit.index], fit.label)
        cs = model.predict_proba(x[cal.index])[:, 1]
        es = model.predict_proba(x[evaluation.index])[:, 1]
        threshold = cut(cs)
        for car, score in zip(cal.car, cs):
            calibration.append(dict(method=method, car=int(car), score=float(score), threshold=threshold))
        for car, label, score in zip(evaluation.car, evaluation.label, es):
            rows.append(dict(method=method, car=int(car), label=int(label), raw_score=float(score),
                             score=float(1-(1+sum(cs >= score))/(len(cs)+1)), threshold=threshold,
                             **decision(score, threshold)))
    return rows, calibration, limits


def run(raw, cache, out):
    raw, cache, out = Path(raw), Path(cache), Path(out)
    if out.exists():
        raise ValueError('Refuse existing output')
    protocol = json.loads(PROTOCOL.read_text()); verify(protocol)
    names = json.loads((ROOT/'data/processed/vehicle_feature_names.json').read_text())
    if set(names) & {'car', 'label', 'source', 'timestamp', 'mileage', 'snippets_available', 'snippets_sampled'}:
        raise ValueError('Identifier/outcome feature forbidden')
    oldroles = pd.read_csv(ROOT/'data/splits/v6_profile_development_roles.csv')
    inner_rows, outer_rows, selected, calibration, role_rows, limits_rows, choices, audits = [], [], [], [], [], [], [], []
    out.mkdir(parents=True)
    (out/'protocol.json').write_bytes(PROTOCOL.read_bytes())
    for source in SOURCES:
        data = pd.read_csv(ROOT/f'data/processed/{source}_vehicle_features.csv').sort_values('car').reset_index(drop=True)
        old = data[names].to_numpy()
        if not np.isfinite(old).all() or data.car.nunique() != len(data):
            raise ValueError('Bad old features')
        ids = oldroles.loc[(oldroles.source == source) & (oldroles.role == 'outer_development'), 'car']
        if len(ids) != len(data) or ids.nunique() != len(data) or set(ids) != set(data.car):
            raise ValueError('Outer-fold coverage mismatch')
        target = cache/source
        if not target.exists():
            extract(source, raw/f'battery_{source}.tar.gz', target, data.car)
        cars, spreads, audit = load_cache(target, source, data.car); audits.append(audit)
        builder = TransientFeatures(cars, spreads, data.car)
        for fold in range(5):
            test_ids = set(oldroles.loc[(oldroles.source == source) & (oldroles.fold == fold) &
                                        (oldroles.role == 'outer_development'), 'car'])
            test = data[data.car.isin(test_ids)]; pool = data[~data.car.isin(test_ids)]
            local = []

            def record(inner, groups, limits):
                check_groups(groups)
                for role, frame in groups.items():
                    role_rows.extend(dict(source=source, fold=fold, inner=inner, role=role, car=int(c)) for c in frame.car)
                limits_rows.append(dict(source=source, fold=fold, inner=inner,
                                        voltage_spread_limit=float(limits[0]), temperature_spread_limit=float(limits[1]),
                                        normal_fit_ids=sorted(map(int, groups['fit'].loc[groups['fit'].label == 0, 'car']))))

            for inner, (i, j) in enumerate(StratifiedKFold(3, shuffle=True, random_state=SEED+fold).split(pool, pool.label)):
                fit, cal = roles(pool.iloc[i], SEED+100*fold+inner); val = pool.iloc[j]
                rows, cs, limits = evaluate(data, old, builder, fit, cal, val)
                local.extend(dict(source=source, fold=fold, inner=inner, **r) for r in rows)
                calibration.extend(dict(source=source, fold=fold, inner=inner, **r) for r in cs)
                record(inner, dict(fit=fit, calibration=cal, evaluation=val), limits)
            inner_rows.extend(local)
            q = pd.DataFrame(local); q['score'] = q.raw_score
            rank = rank_candidates(q); winner = str(rank.iloc[0].method)
            choices.extend(dict(source=source, fold=fold, selected=bool(r.method == winner), **r._asdict())
                           for r in rank.itertuples(index=False))
            fit, cal = roles(pool, SEED+1000+fold)
            rows, cs, limits = evaluate(data, old, builder, fit, cal, test)
            outer_rows.extend(dict(source=source, fold=fold, **r) for r in rows)
            selected.extend(dict(source=source, fold=fold, **r) for r in rows if r['method'] == winner)
            calibration.extend(dict(source=source, fold=fold, inner=-1, **r) for r in cs)
            record(-1, dict(fit=fit, calibration=cal, evaluation=test), limits)
            print(json.dumps(dict(source=source, fold=fold, selected=winner)), flush=True)
        del builder, cars, spreads
    for name, rows in [('inner_predictions.csv', inner_rows), ('outer_all.csv', outer_rows),
                       ('outer_selected.csv', selected), ('calibration.csv', calibration),
                       ('roles.csv', role_rows), ('selection.csv', choices)]:
        pd.DataFrame(rows).to_csv(out/name, index=False)
    (out/'fitted_limits.json').write_text(json.dumps(limits_rows, indent=2)+'\n')
    all_metrics, primary = [], []
    for policy, frame in [('inner_selected', pd.DataFrame(selected)), ('diagnostic', pd.DataFrame(outer_rows))]:
        keys = ['source'] if policy == 'inner_selected' else ['source', 'method']
        for key, g in frame.groupby(keys):
            source = key[0]
            if g.car.nunique() != len(g):
                raise ValueError('Duplicate prediction')
            m = metrics(g.label, g.score, g.predicted_anomaly)
            m.update(source=source, policy=policy, method='inner_selected' if policy == 'inner_selected' else key[1],
                     abstentions=int(g.abstained.sum()), development_gates_met=bool(m['auc'] >= .75 and m['recall'] >= .7
                        and m['fpr'] <= .1 and m['AP'] > m['prevalence']))
            all_metrics.append(m)
            if policy == 'inner_selected':
                primary.append(m)
    pd.DataFrame(all_metrics).to_csv(out/'comparison.csv', index=False)
    verify(protocol)
    summary = dict(status='EXPOSED_TWO_PROFILE_DEVELOPMENT_ONLY', evs=149, classifier_fits=240,
                   sources=list(SOURCES), brand1_evaluated=False, independent_external_evs=0,
                   battery_ev_validation_passed=False, g5_passed=False, g6_passed=False,
                   v11_candidates_replaced=False, primary_policy='inner_selected', results=primary,
                   all_target_development_gates_met=all(x['development_gates_met'] for x in primary),
                   protocol_sha256=sha(PROTOCOL), script_sha256=sha(__file__), transient_feature_names=NAMES,
                   source_audits=audits, versions=dict(python=platform.python_version(), sklearn=sklearn.__version__,
                                                     numpy=np.__version__, pandas=pd.__version__),
                   limitation='All EVs previously exposed; no independent validation. Brand2 published ID230 has no signals and is outside the pre-existing 49-EV cohort; not newly excluded. Longest runs are sample fractions, not elapsed seconds. No snippet failure timing labels.')
    (out/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    (out/'SHA256.json').write_text(json.dumps({p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}, indent=2)+'\n')
    print(json.dumps(summary), flush=True)
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--raw', required=True, type=Path)
    p.add_argument('--cache', required=True, type=Path); p.add_argument('--out', required=True, type=Path)
    a = p.parse_args(); run(a.raw, a.cache, a.out)
