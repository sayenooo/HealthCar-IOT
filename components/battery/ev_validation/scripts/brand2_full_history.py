"""Paired brand2 development comparison using the frozen v11 old__et baseline."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import tarfile

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier

from develop_profiles_v7 import cut, metrics
from prepare_external import aggregate, snippet_features, SENSORS
from restricted_source_reader import load

ROOT = Path(__file__).resolve().parents[1]
V11 = ROOT / 'reports/experiments/20261105_feature_augmentation_v11'
MISSES = {215, 219, 225, 239, 240}
SCOPES = ('legacy_sample', 'clean_sample', 'clean_full')
SHA = '9fa79298743de34fb84f75286159ce3678717877034fea05c0306a13979bfb47'


def scan(archive, archived):
    with archive.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == SHA
    records = defaultdict(list)
    owners = defaultdict(set)
    labels = {}
    columns = None
    with tarfile.open(archive, 'r|gz') as stream:
        for member in stream:
            if not member.isfile():
                continue
            if 'label/' in member.name and member.name.endswith('.csv'):
                table = pd.read_csv(io.BytesIO(stream.extractfile(member).read()))
                labels.update(zip(table.car, table.label))
                continue
            if not member.name.endswith('.pkl'):
                continue
            obj = load(stream.extractfile(member).read())
            if member.name.endswith('column.pkl'):
                columns = list(obj)
                continue
            a, meta = obj
            car = int(meta['car'])
            assert a.shape == (128, 8) and np.isfinite(a).all()
            assert np.all(np.diff(a[:, 7]) > 0)
            assert (str(meta['label']) != '00') == bool(archived.at[car, 'label'])
            digest = hashlib.sha256(np.ascontiguousarray(a[:, :7], dtype='<f8').tobytes()).digest()
            inverted = bool(np.any(a[:, 3] < a[:, 4]) or np.any(a[:, 5] < a[:, 6]))
            owners[digest].add(car)
            rank = hashlib.sha256(member.name.encode()).digest()
            records[car].append((rank, digest, inverted, snippet_features(a)))
    assert columns == SENSORS + ['timestamp']
    assert set(labels) - set(records) == {230}
    assert labels.keys() >= set(archived.index) == set(records)
    assert all(labels[c] == y for c, y in archived.label.items())
    return records, {d for d, cars in owners.items() if len(cars) > 1}


def run(archive, out):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Choose a fresh output directory')
    archived = pd.read_csv(ROOT / 'data/processed/brand2_vehicle_features.csv').set_index('car').sort_index()
    names = json.loads((ROOT / 'data/processed/vehicle_feature_names.json').read_text())
    manifest = json.loads((V11 / 'EVIDENCE_SHA256.json').read_text())
    for name in ['outer_all.csv', 'roles.csv']:
        assert hashlib.sha256((V11 / name).read_bytes()).hexdigest() == manifest[name]
    prior = pd.read_csv(V11 / 'outer_all.csv', float_precision='round_trip').query("source == 'brand2'")
    common = prior.groupby(['label', 'car']).predicted_anomaly.max().loc[1]
    assert set(common[common == 0].index) == MISSES
    roles = pd.read_csv(V11 / 'roles.csv').query("source == 'brand2' and inner == -1")
    baseline = prior.query("method == 'old__et'").set_index('car')
    records, cross = scan(archive, archived)
    views = {scope: {} for scope in SCOPES}
    rows, spread_rows, operating = [], [], {}
    # Same ordering as prepare_external.snippet_features and the archived feature names.
    per_snippet = [name.removeprefix('median__') for name in names if name.startswith('median__')]
    for car, history in sorted(records.items()):
        history.sort(key=lambda row: row[0])
        data = np.stack([row[3] for row in history])
        duplicate = np.array([row[1] in cross for row in history])
        inverted = np.array([row[2] for row in history])
        sample = np.arange(len(data)) < 256
        valid = ~(duplicate | inverted)
        masks = [sample & ~duplicate, sample & valid, valid]
        for scope, mask in zip(SCOPES, masks):
            views[scope][car] = aggregate(data[mask])
        assert masks[0].sum() == archived.at[car, 'snippets_sampled']
        assert np.allclose(views['legacy_sample'][car], archived.loc[car, names].astype(float), rtol=1e-8, atol=1e-9), car
        label = int(archived.at[car, 'label'])
        cohort = 'shared_miss' if car in MISSES else ('other_anomaly' if label else 'normal')
        rows.append(dict(car=car, label=label, cohort=cohort, raw=len(history), inverted=inverted.sum(),
                         duplicate_after_qc=(duplicate & ~inverted).sum(), clean=valid.sum(),
                         selected_clean=masks[1].sum()))
        operating[car] = data[valid][:, [per_snippet.index(n) for n in ['current__mean', 'soc__mean']]]
        for name in ['cell_voltage_spread__mean', 'cell_voltage_spread__max', 'temperature_spread__mean', 'temperature_spread__max']:
            values = data[:, per_snippet.index(name)]
            spread_rows.append(dict(car=car, cohort=cohort, feature=name,
                sampled_q90=np.quantile(values[masks[1]], .9), sampled_max=values[masks[1]].max(),
                full_max=values[valid].max()))
    totals = pd.DataFrame(rows).sum(numeric_only=True)
    assert list(totals[['raw', 'inverted', 'duplicate_after_qc', 'clean']]) == [194245, 1144, 239, 192862]
    spreads = pd.DataFrame(spread_rows)
    for _, group in spreads.groupby('feature'):
        limits = group.loc[group.cohort == 'normal', ['sampled_q90', 'sampled_max', 'full_max']].quantile(.95)
        spreads.loc[group.index, 'sampling_peak'] = ((group.sampled_max <= limits.sampled_max)
            & (group.full_max > limits.full_max) & (group.full_max > group.sampled_max + 1e-10))
        spreads.loc[group.index, 'pooling_tail'] = (group.sampled_q90 <= limits.sampled_q90) & (group.sampled_max > limits.sampled_max)
    predictions, support = [], {}
    # Source summaries are descriptive only. The classifier has exactly the original 324 predictors.
    for fold, part in roles.groupby('fold'):
        groups = {role: sorted(group.car) for role, group in part.groupby('role')}
        fit, cal, test = (groups[k] for k in ['fit', 'calibration', 'outer_development'])
        assert not (set(fit) & set(cal) or set(fit) & set(test) or set(cal) & set(test))
        assert set(fit + cal + test) == set(archived.index) and not archived.loc[cal, 'label'].any()
        reference = np.concatenate([operating[c] for c in fit if archived.at[c, 'label'] == 0])
        low, high = np.quantile(reference, [.01, .99], axis=0)
        for car in test:
            support[car] = np.mean(np.all((operating[car] >= low) & (operating[car] <= high), axis=1))
        for scope in SCOPES:
            # Use archived bytes for the legacy control, including CSV roundoff.
            features = archived[names] if scope == 'legacy_sample' else pd.DataFrame.from_dict(views[scope], orient='index')
            model = ExtraTreesClassifier(n_estimators=300, min_samples_leaf=2, max_features=.5,
                class_weight='balanced', random_state=20261105, n_jobs=1)
            model.fit(features.loc[fit].to_numpy(), archived.loc[fit, 'label'])
            scores = model.predict_proba(features.loc[test].to_numpy())[:, 1]
            cs = model.predict_proba(features.loc[cal].to_numpy())[:, 1]
            threshold = cut(cs)
            for car, score in zip(test, scores):
                decision = int(score > threshold)
                if scope == 'legacy_sample':
                    assert decision == baseline.at[car, 'predicted_anomaly']
                    assert np.isclose(score, baseline.at[car, 'raw_score'], atol=1e-12, rtol=0)
                predictions.append(dict(car=car, fold=fold, scope=scope, label=int(archived.at[car, 'label']),
                    raw_score=score, threshold=threshold, predicted_anomaly=decision,
                    score=1 - (1 + np.sum(cs >= score)) / (len(cs) + 1)))
    cases = pd.DataFrame(rows)
    cases['fraction_within_fit_normal_current_soc_bounds'] = cases.car.map(support)
    pred = pd.DataFrame(predictions)
    results = []
    for scope, g in pred.groupby('scope'):
        assert len(g) == g.car.nunique() == 49
        m = metrics(g.label, g.score, g.predicted_anomaly)
        results.append(dict(scope=scope, **m, gates_met=bool(m['recall'] >= .7 and m['fpr'] <= .1 and m['auc'] >= .75 and m['AP'] > m['prevalence'])))
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in [('vehicles', cases), ('spread_audit', spreads), ('predictions', pred)]:
        frame.to_csv(out / (name + '.csv'), index=False)
    (out / 'results.json').write_text(json.dumps(dict(results=results, archive_sha256=SHA,
        shared_misses=sorted(MISSES), independent_test=False, full_validation=False), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    run(args.archive, args.out)
