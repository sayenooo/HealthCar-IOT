"""Predeclared source-normalized pooled learning; exposed development EVs only."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / 'components/battery/ev_validation'
sys.path.insert(0, str(ROOT / 'scripts'))
from develop_profiles_v7 import SEED, roles, cut, metrics
from develop_profiles_v9 import rank_candidates

SOURCES = ('brand1', 'brand2', 'brand3')
METHODS = ('local_et', 'local_logistic', 'pooled_et', 'pooled_logistic')
PROTOCOL = REPO / 'docs/battery_v12_pooled_protocol_20261121.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normal_transform(fit, names):
    """Location/scale use only this source's normal FIT vehicles."""
    x = fit.loc[fit.label == 0, names].to_numpy(dtype=float)
    if len(x) < 4 or not np.isfinite(x).all():
        raise ValueError('Insufficient finite normal FIT vehicles')
    center = np.median(x, axis=0)
    scale = np.maximum.reduce([np.quantile(x, .75, axis=0) - np.quantile(x, .25, axis=0),
                               .01 * np.abs(center), np.full(x.shape[1], 1e-6)])
    return center, scale


def transform(frame, names, fitted):
    center, scale = fitted
    x = frame[names].to_numpy(dtype=float)
    if not np.isfinite(x).all():
        raise ValueError('Nonfinite features: refuse dropping EVs')
    return np.clip((x - center) / scale, -20., 20.)


def balanced_weights(source, labels):
    """Equal total weight for each source/class, then mean weight one."""
    source, labels = np.asarray(source), np.asarray(labels)
    w = np.zeros(len(labels), dtype=float)
    for s in np.unique(source):
        for y in (0, 1):
            mask = (source == s) & (labels == y)
            if not mask.any():
                raise ValueError('Each source needs both FIT classes')
            w[mask] = 1 / mask.sum()
    return w / w.mean()


def estimator(kind):
    if kind == 'et':
        return ExtraTreesClassifier(n_estimators=300, min_samples_leaf=2, max_features=.5,
                                    n_jobs=1, random_state=20261121)
    if kind == 'logistic':
        return make_pipeline(StandardScaler(), LogisticRegression(C=.1, max_iter=5000,
                                                                   random_state=20261121))
    raise ValueError(kind)


def train(kind, x, y, weights):
    model = estimator(kind)
    if kind == 'logistic':
        model.fit(x, y, standardscaler__sample_weight=weights,
                  logisticregression__sample_weight=weights)
    else:
        model.fit(x, y, sample_weight=weights)
    return model


def decision(score, threshold):
    delta = float(score) - float(threshold)
    boundary = abs(delta) <= 1e-12 + 1e-12 * abs(threshold)
    return dict(predicted_anomaly=int(delta > 0 and not boundary),
                abstained=boundary, strict_prediction=int(delta > 0))


def validate_groups(groups):
    for source in SOURCES:
        g = groups[source]
        ids = [set(g[k].car) for k in ('fit', 'calibration', 'evaluation')]
        if any(ids[i] & ids[j] for i in range(3) for j in range(i)):
            raise ValueError('Vehicle leakage between roles')
        if any(len(g[k]) != g[k].car.nunique() for k in g):
            raise ValueError('Duplicate EV')
        if not (g['calibration'].label == 0).all():
            raise ValueError('Calibration must be normal-only')


def evaluate_groups(groups, names, source_order=SOURCES):
    """Fits never receive calibration/evaluation rows. Evaluation labels are output only."""
    validate_groups(groups)
    views, fits, labels, sources = {}, [], [], []
    for s in source_order:
        g = groups[s]
        fitted = normal_transform(g['fit'], names)
        views[s] = {role: transform(frame, names, fitted) for role, frame in g.items()}
        fits.append(views[s]['fit']); labels.extend(g['fit'].label)
        sources.extend([s] * len(g['fit']))
    x, y = np.concatenate(fits), np.asarray(labels)
    pooled = {k: train(k, x, y, balanced_weights(sources, y)) for k in ('et', 'logistic')}
    rows, calibration = [], []
    for s in source_order:
        g, view = groups[s], views[s]
        for method in METHODS:
            scope, kind = method.split('_')
            model = pooled[kind] if scope == 'pooled' else train(
                kind, view['fit'], g['fit'].label,
                balanced_weights([s] * len(g['fit']), g['fit'].label))
            cs = model.predict_proba(view['calibration'])[:, 1]
            es = model.predict_proba(view['evaluation'])[:, 1]
            threshold = cut(cs)
            for car, score in zip(g['calibration'].car, cs):
                calibration.append(dict(source=s, method=method, car=int(car),
                                        score=float(score), threshold=threshold))
            for car, label, score in zip(g['evaluation'].car, g['evaluation'].label, es):
                rows.append(dict(source=s, method=method, car=int(car), label=int(label),
                                 raw_score=float(score), score=float(1-(1+sum(cs >= score))/(len(cs)+1)),
                                 threshold=threshold, normal_calibration_evs=len(cs),
                                 **decision(score, threshold)))
    return rows, calibration


def verify_protocol(protocol):
    for path, expected in protocol['sha256'].items():
        if sha(REPO / path) != expected:
            raise ValueError('Frozen input changed: ' + path)


def run(out):
    out = Path(out)
    if out.exists():
        raise ValueError('Refuse existing output')
    protocol = json.loads(PROTOCOL.read_text())
    verify_protocol(protocol)
    names = json.loads((ROOT / 'data/processed/vehicle_feature_names.json').read_text())
    if set(names) & {'car', 'label', 'source', 'timestamp', 'mileage', 'snippets_available', 'snippets_sampled'}:
        raise ValueError('Identifier/outcome feature forbidden')
    data = {s: pd.read_csv(ROOT / f'data/processed/{s}_vehicle_features.csv').sort_values('car').reset_index(drop=True)
            for s in SOURCES}
    oldroles = pd.read_csv(ROOT / 'data/splits/v6_profile_development_roles.csv')
    for s in SOURCES:
        d = data[s]
        ids = oldroles.loc[(oldroles.source == s) & (oldroles.role == 'outer_development'), 'car']
        if len(ids) != len(d) or ids.nunique() != len(d) or set(ids) != set(d.car):
            raise ValueError('Outer fold coverage invalid')
    out.mkdir(parents=True)
    (out / 'protocol.json').write_text(json.dumps(protocol, indent=2) + '\n')
    inner_rows, outer_rows, selected, role_rows, choices, calibration = [], [], [], [], [], []

    def record(groups, fold, inner):
        validate_groups(groups)
        for s, g in groups.items():
            for role, frame in g.items():
                role_rows.extend(dict(source=s, fold=fold, inner=inner, role=role, car=int(c)) for c in frame.car)

    for fold in range(5):
        pools, tests, inner_splits = {}, {}, {}
        for s in SOURCES:
            ids = set(oldroles.loc[(oldroles.source == s) & (oldroles.fold == fold) &
                                   (oldroles.role == 'outer_development'), 'car'])
            tests[s] = data[s][data[s].car.isin(ids)]
            pools[s] = data[s][~data[s].car.isin(ids)]
            inner_splits[s] = list(StratifiedKFold(3, shuffle=True, random_state=SEED+fold).split(pools[s], pools[s].label))
        local = []
        for inner in range(3):
            groups = {}
            for s in SOURCES:
                i, j = inner_splits[s][inner]
                fit, cal = roles(pools[s].iloc[i], SEED+100*fold+inner)
                groups[s] = dict(fit=fit, calibration=cal, evaluation=pools[s].iloc[j])
            record(groups, fold, inner)
            rows, cs = evaluate_groups(groups, names)
            local.extend(dict(fold=fold, inner=inner, **r) for r in rows)
            calibration.extend(dict(fold=fold, inner=inner, **r) for r in cs)
        inner_rows.extend(local)
        winners = {}
        for s in SOURCES:
            q = pd.DataFrame([r for r in local if r['source'] == s])
            # v9 ranker expects raw scores for within-fold AUC, not coarsened tail ranks.
            q['score'] = q['raw_score']
            rank = rank_candidates(q)
            winners[s] = str(rank.iloc[0].method)
            choices.extend(dict(source=s, fold=fold, selected=bool(r.method == winners[s]),
                                **r._asdict()) for r in rank.itertuples(index=False))
        groups = {}
        for s in SOURCES:
            fit, cal = roles(pools[s], SEED+1000+fold)
            groups[s] = dict(fit=fit, calibration=cal, evaluation=tests[s])
        record(groups, fold, -1)
        rows, cs = evaluate_groups(groups, names)
        outer_rows.extend(dict(fold=fold, **r) for r in rows)
        selected.extend(dict(fold=fold, **r) for r in rows if r['method'] == winners[r['source']])
        calibration.extend(dict(fold=fold, inner=-1, **r) for r in cs)
        print(json.dumps(dict(fold=fold, selected=winners)), flush=True)
    for filename, rows in [('inner_predictions.csv', inner_rows), ('outer_all.csv', outer_rows),
                           ('outer_selected.csv', selected), ('roles.csv', role_rows),
                           ('selection.csv', choices), ('calibration.csv', calibration)]:
        pd.DataFrame(rows).to_csv(out / filename, index=False)
    results = []
    for s, g in pd.DataFrame(selected).groupby('source'):
        if len(g) != len(data[s]) or len(g) != g.car.nunique():
            raise ValueError('Lost or duplicated evaluation EVs')
        m = metrics(g.label, g.score, g.predicted_anomaly)
        m.update(source=s, abstentions=int(g.abstained.sum()),
                 development_gates_met=bool(m['auc'] >= .75 and m['recall'] >= .7 and m['fpr'] <= .1 and m['AP'] > m['prevalence']))
        results.append(m)
    verify_protocol(protocol)
    summary = dict(status='EXPOSED_NESTED_DEVELOPMENT_ONLY', battery_ev_validation_passed=False,
                   independent_external_evs=0, production_enabled=False, v11_candidates_replaced=False,
                   evs=347, classifier_fits=160, primary_policy='inner_selected', results=results,
                   all_development_gates_met=all(x['development_gates_met'] for x in results),
                   protocol_sha256=sha(PROTOCOL), script_sha256=sha(__file__),
                   versions=dict(python=platform.python_version(), numpy=np.__version__,
                                 pandas=pd.__version__, sklearn=sklearn.__version__),
                   abstention_policy='No automatic positive at numerical boundary; keep EV in all denominators; abstention is not a healthy verdict',
                   limitation='All 347 EVs previously exposed. Shared-source learning requires correct source mapping and fitted source normalizer. No unseen-source or independent validation claim.')
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    (out / 'SHA256.json').write_text(json.dumps({p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}, indent=2) + '\n')
    print(json.dumps(summary), flush=True)
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    run(parser.parse_args().out)
