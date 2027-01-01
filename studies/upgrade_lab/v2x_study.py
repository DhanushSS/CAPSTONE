"""Frozen receiver-side comparison on pinned VeReMi NextGen archives."""
import argparse
import csv
import json
import math
import random
import sys
from collections import Counter, deque
from dataclasses import replace
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "simulation"))
from verdicttrace.bench import data
from verdicttrace.bench.models import contextual_features, tree_score

SOURCES = (data.VEREMI, data.STOP, data.URBAN, data.URBAN_STOP)
NAMES = ("highway_braking", "highway_stop", "urban_braking", "urban_stop")
HORIZON = 15_000_000_000


def features(obs, past, peaks, history):
    base = contextual_features(obs, past, peaks)
    recent = history.setdefault(obs.alias, deque())
    if not base[2]:
        recent.clear()
    while recent and obs.received_ns - recent[0][0] > HORIZON:
        recent.popleft()
    # Only receiver-observed history. Units are seconds, metres and m/s.
    seconds = (obs.received_ns - recent[0][0]) * 1e-9 if recent else 0.0
    drop = max([obs.speed] + [r[1] for r in recent]) - obs.speed
    peak = max([base[4]] + [r[2] for r in recent])
    last = recent[-1] if recent else None
    dt = (obs.sent_ns - last[5]) * 1e-9 if last else 0.0
    moved = math.hypot(obs.x - last[3], obs.y - last[4]) if last else 0.0
    stopped = abs(obs.speed) < .2
    duration = 0.0
    if stopped and last and last[6]:
        duration = min(15., last[7] + dt)
    frozen = 0
    if stopped and last and last[6] and moved < .025:
        frozen = min(10, last[8] + 1)
    recent.append((obs.received_ns, obs.speed, base[4], obs.x, obs.y,
                   obs.sent_ns, stopped, duration, frozen))
    counts = tuple(sum(r[0] >= obs.received_ns - window for r in recent)
                   for window in (1_000_000_000, 5_000_000_000))
    return base + (seconds, drop, peak, duration, dt, moved, frozen, *counts)


def load(folder, spec, split, jitter=0.0):
    x, y, keys = [], [], []
    offsets = {}
    rng = random.Random(25711)
    for messages in data.cam_files(folder/spec.filename, split, spec):
        past, peaks, history = {}, {}, {}
        for obs, label, key in messages:
            if jitter:
                if key not in offsets:
                    offsets[key] = (rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter))
                dx, dy = offsets[key]
                obs = replace(obs, x=obs.x+dx, y=obs.y+dy)
            x.append(features(obs, past, peaks, history))
            y.append(label)
            keys.append(key)
    return np.asarray(x), np.asarray(y, dtype=bool), keys


def scores(y, flags, wt=None):
    if wt is None:
        wt = np.ones(len(y), dtype=np.int64)
    tp, fp, tn, fn = [wt[t].sum().item() for t in
                      (y & flags, ~y & flags, ~y & ~flags, y & ~flags)]
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn), fpr=fp/(tn+fp), f1=2*tp/(2*tp+fp+fn))


def choose_cut(preds, truths):
    # Evaluate only complete score ties. Maximise mean F1 under each 1% limit.
    cuts = np.unique(np.concatenate([*preds, [1.01]]))
    objective = np.zeros(len(cuts))
    possible = np.ones(len(cuts), dtype=bool)
    for p, y in zip(preds, truths):
        tp = y.sum() - np.searchsorted(np.sort(p[y]), cuts)
        fp = (~y).sum() - np.searchsorted(np.sort(p[~y]), cuts)
        possible &= fp <= .01 * (~y).sum()
        objective += tp * 2 / (tp + fp + y.sum())
    return float(cuts[np.where(possible & (objective == objective[possible].max()))[0][-1]])


def weights(keys):
    counts = Counter(keys)
    return np.array([1 / counts[k] for k in keys])


def run(folder, dest):
    saved = json.loads((ROOT/'simulation/results/models.json').read_text())
    tree = saved['trees']['five_seconds']
    train = [load(folder, s, 'Train') for s in SOURCES[:2]]
    val = [load(folder, s, 'Validation') for s in SOURCES[:2]]
    X = np.vstack([b[0] for b in train])
    Y = np.concatenate([b[1] for b in train])
    keys = train[0][2] + train[1][2]
    val_keys = set(val[0][2]) | set(val[1][2])
    assert set(keys).isdisjoint(val_keys)
    seen = set(keys) | val_keys
    predictors = {'five_seconds': lambda x: np.array([tree_score(tree, row[:7]) for row in x])}
    predictors['review_cut'] = predictors['five_seconds']
    thresholds = {'five_seconds':saved['thresholds']['five_seconds'], 'review_cut':saved['review_cut']}
    for name, columns in [('same_inputs', list(range(7))),
                          ('speed_memory', [0,1,2,3,4,6,7,8,9,10,11]),
                          ('motion_memory', list(range(14)))]:
        model = HistGradientBoostingClassifier(max_iter=90, max_leaf_nodes=12,
            learning_rate=.08, min_samples_leaf=80, l2_regularization=1.,
            early_stopping=False, random_state=51)
        model.fit(X[:, columns], Y, sample_weight=weights(keys))
        def predict(x, m=model, cols=columns):
            return m.predict_proba(x[:, cols])[:, 1]
        predictors[name] = predict
        thresholds[name] = choose_cut([predict(b[0]) for b in val], [b[1] for b in val])
    # Follow-up after the original motion model failed a highway jitter test.
    # Mix each scene with perturbed copies and divide weights across copies.
    aug_train = train + [load(folder, s, 'Train', jitter)
                         for jitter in (.10,.30) for s in SOURCES[:2]]
    aug_val = val + [load(folder, s, 'Validation', jitter)
                     for jitter in (.10,.30) for s in SOURCES[:2]]
    for name, columns in [('cadence', [0,1,2,3,4,6,7,8,9,10,11,14,15]),
                          ('augmented', list(range(16)))]:
        boosted = HistGradientBoostingClassifier(max_iter=90, max_leaf_nodes=12,
            learning_rate=.08, min_samples_leaf=80, l2_regularization=1.,
            early_stopping=False, random_state=51)
        if name == 'cadence':
            boosted.fit(X[:,columns], Y, sample_weight=weights(keys))
        else:
            boosted.fit(np.vstack([b[0][:,columns] for b in aug_train]),
                        np.tile(Y,3), sample_weight=np.tile(weights(keys),3)/3)
        def followup(x, m=boosted, cols=columns):
            return m.predict_proba(x[:,cols])[:,1]
        predictors[name] = followup
        thresholds[name] = choose_cut([followup(b[0]) for b in aug_val], [b[1] for b in aug_val])
    rows = []
    def evaluate(batch, split, name, noise):
        x, y, ids = batch
        w = weights(ids)
        for method, model in predictors.items():
            flags = model(x) >= thresholds[method]
            result = scores(y, flags)
            weighted = scores(y, flags, w)
            rows.append(dict(split=split, scene=name, jitter_m=noise, method=method,
                             cutoff=thresholds[method], **result, weighted_f1=weighted['f1']))
            print(split, name, noise, method, round(result['f1'], 5), result['fp'], flush=True)
    for i, batch in enumerate(aug_val):
        evaluate(batch, 'Validation', NAMES[i%2], [0., .10, .30][i//2])
    for spec,name in zip(SOURCES,NAMES):
        for noise in ([0., .10, .20] if 'stop' in name else [0., .10]):
            batch = load(folder, spec, 'Test', noise)
            assert seen.isdisjoint(batch[2])
            evaluate(batch, 'Test', name, noise)
            del batch
    with dest.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    run(args.folder, args.dest)
