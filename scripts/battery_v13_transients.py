"""Raw spread tails and within-snippet persistence; no outcome-dependent extraction."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tarfile

import numpy as np

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / 'components/battery/ev_validation'
sys.path.insert(0, str(ROOT / 'scripts'))
from restricted_source_reader import load

CHANNELS = ['volt', 'current', 'soc', 'max_single_volt', 'min_single_volt', 'max_temp', 'min_temp', 'timestamp']
ARCHIVES = {
    'brand2': '9fa79298743de34fb84f75286159ce3678717877034fea05c0306a13979bfb47',
    'brand3': 'afb5fb2a762cceb5627c112ed2d8d981590274e7f44239321d64384e317b4fd0',
}
STATIC = ['peak_q95', 'peak_q99', 'peak_max', 'peak_top1_mean', 'jump_q95', 'jump_q99']
DYNAMIC = ['point_exceed_fraction', 'snippet_exceed_fraction', 'run_q95_fraction', 'run_max_fraction', 'mean_excess_scaled']
NAMES = [f'{s}__{f}' for s in ('voltage_spread', 'temperature_spread') for f in STATIC+DYNAMIC]


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def longest_runs(mask):
    """Maximum adjacent exceedances per 128-sample snippet; not a duration in seconds."""
    mask = np.asarray(mask, dtype=bool)
    current = np.zeros(mask.shape[0], dtype=np.int16)
    longest = current.copy()
    for j in range(mask.shape[1]):
        current = np.where(mask[:, j], current+1, 0)
        longest = np.maximum(longest, current)
    return longest


def extract(source, archive, cache, expected_ids):
    cache = Path(cache)
    if cache.exists():
        raise ValueError('Refuse existing cache; reuse only through verified load_cache')
    if sha(archive) != ARCHIVES[source]:
        raise ValueError('Original archive hash mismatch')
    counters = Counter(); owners = {}; cross = set(); cars = []; arrays = []; digests = []
    columns = None
    with tarfile.open(archive, 'r|gz') as tar:
        for member in tar:
            if not member.isfile() or not member.name.endswith('.pkl'):
                continue
            obj = load(tar.extractfile(member).read())
            if member.name.endswith('column.pkl'):
                columns = list(obj); continue
            a, meta = obj; counters['raw'] += 1
            if a.shape != (128, 8) or not np.isfinite(a).all():
                counters['shape_or_nonfinite'] += 1; continue
            if not np.all(np.diff(a[:, 7]) > 0):
                counters['nonincreasing_time'] += 1; continue
            if np.any(a[:, 3] < a[:, 4]) or np.any(a[:, 5] < a[:, 6]):
                counters['inverted_extrema'] += 1; continue
            car = int(meta['car'])
            digest = hashlib.sha256(np.ascontiguousarray(a[:, :7], dtype='<f8').tobytes()).digest()
            if digest in owners and owners[digest] != car:
                cross.add(digest)
            owners.setdefault(digest, car)
            cars.append(car); digests.append(digest)
            arrays.append(np.column_stack([a[:, 3]-a[:, 4], a[:, 5]-a[:, 6]]))
            if counters['raw'] % 50000 == 0:
                print(json.dumps(dict(source=source, extraction=dict(counters))), flush=True)
    if columns != CHANNELS:
        raise ValueError('Channel schema mismatch')
    keep = np.array([d not in cross for d in digests])
    counters['cross_vehicle_duplicates_removed'] = int((~keep).sum())
    counters['clean'] = int(keep.sum())
    car = np.asarray(cars)[keep]
    spread = np.asarray(arrays, dtype=np.float64)[keep]
    if set(car) != set(expected_ids):
        raise ValueError('Missing/extra EV coverage; no denominator reduction allowed')
    cache.mkdir(parents=True)
    np.save(cache / 'car.npy', car, allow_pickle=False)
    np.save(cache / 'spread.npy', spread, allow_pickle=False)
    meta = dict(source=source, archive_sha256=ARCHIVES[source], extractor_sha256=sha(__file__),
                channel_order=CHANNELS, qc=dict(counters), observed_evs=len(set(car)),
                shapes=dict(car=list(car.shape), spread=list(spread.shape)),
                hashes={n: sha(cache/n) for n in ('car.npy', 'spread.npy')})
    (cache / 'provenance.json').write_text(json.dumps(meta, indent=2)+'\n')
    return meta


def load_cache(cache, source, expected_ids):
    cache = Path(cache); meta = json.loads((cache/'provenance.json').read_text())
    if (meta['source'] != source or meta['archive_sha256'] != ARCHIVES[source]
            or meta['extractor_sha256'] != sha(__file__)):
        raise ValueError('Cache provenance mismatch')
    for name in ('car.npy', 'spread.npy'):
        if sha(cache/name) != meta['hashes'][name]:
            raise ValueError('Cache bytes changed')
    car = np.load(cache/'car.npy', allow_pickle=False)
    spread = np.load(cache/'spread.npy', allow_pickle=False, mmap_mode='r')
    if set(car) != set(expected_ids) or spread.shape != (len(car), 128, 2):
        raise ValueError('Cache coverage/schema mismatch')
    if not np.isfinite(spread).all() or np.any(spread < 0):
        raise ValueError('Invalid spreads')
    return car, spread, meta


class TransientFeatures:
    def __init__(self, car, spread, ids):
        self.ids = list(ids)
        self.values = {c: np.asarray(spread[car == c]) for c in self.ids}
        self.q99 = {}; self.static = {}
        for c, a in self.values.items():
            if not len(a):
                raise ValueError('Unsupported EV')
            self.q99[c] = np.quantile(a.reshape(-1, 2), .99, axis=0)
            peak = a.max(axis=1); jump = np.abs(np.diff(a, axis=1)).max(axis=1)
            n = max(1, int(np.ceil(.01*len(a))))
            self.static[c] = np.stack([np.quantile(peak, .95, axis=0), np.quantile(peak, .99, axis=0),
                                       peak.max(axis=0), np.sort(peak, axis=0)[-n:].mean(axis=0),
                                       np.quantile(jump, .95, axis=0), np.quantile(jump, .99, axis=0)], axis=1)

    def features(self, normal_fit):
        normal_fit = set(normal_fit)
        if len(normal_fit) < 4 or not normal_fit <= set(self.ids):
            raise ValueError('Invalid normal FIT membership')
        # Each normal FIT vehicle has one equal vote, regardless of snippet count.
        limits = np.median(np.stack([self.q99[c] for c in sorted(normal_fit)]), axis=0)
        rows = []
        for c in self.ids:
            a = self.values[c]; row = []
            for j in range(2):
                mask = a[:, :, j] > limits[j]
                run = longest_runs(mask) / a.shape[1]
                row.extend(self.static[c][j])
                row.extend([mask.mean(), mask.any(axis=1).mean(), np.quantile(run, .95), run.max(),
                            np.maximum(a[:, :, j]-limits[j], 0).mean()/max(limits[j], 1e-6)])
            rows.append(row)
        x = np.asarray(rows)
        if x.shape != (len(self.ids), len(NAMES)) or not np.isfinite(x).all():
            raise ValueError('Invalid transient features')
        return x, limits
