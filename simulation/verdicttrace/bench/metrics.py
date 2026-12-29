"""Binary detection accounting. Scores increase with suspicion."""
import math
from collections import Counter


def div(n, d):
    return n/d if d else None


def metrics(y, pred, weights=None):
    if weights is None:
        weights = [1]*len(y)
    if not y or len(y) != len(pred) or len(y) != len(weights):
        raise ValueError("missing or misaligned predictions")
    cells = [0]*4
    for actual, decision, weight in zip(y, pred, weights):
        if actual not in (0, 1) or decision not in (0, 1):
            raise ValueError("nonbinary outcome")
        cells[2*actual+decision] += weight
    tn, fp, fn, tp = cells
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, total=sum(cells),
                precision=div(tp,tp+fp), recall=div(tp,tp+fn), fpr=div(fp,fp+tn),
                f1=div(2*tp, 2*tp+fp+fn))


def predict(scores, threshold):
    return [int(score >= threshold) for score in scores]


def calibrate_control(scores, max_fpr):
    """Strictly above a ranked normal score. Ties may yield fewer false alerts."""
    if not scores or not 0 <= max_fpr < 1 or not all(math.isfinite(x) for x in scores):
        raise ValueError("invalid calibration")
    edge = sorted(scores, reverse=True)[math.floor(max_fpr*len(scores))]
    return math.nextafter(edge, math.inf)


def validation_cut(y, scores, max_fpr):
    """Find a threshold using validation labels alone. Never split ties."""
    if len(y) != len(scores) or set(y) != {0,1} or not 0 <= max_fpr < 1:
        raise ValueError("need both validation classes")
    pos, neg = sum(y), len(y)-sum(y)
    if not all(math.isfinite(x) for x in scores):
        raise ValueError("nonfinite score")
    counts = Counter(zip(scores, y))
    threshold = math.nextafter(max(scores), math.inf)
    best = (0., 0, threshold)
    tp = fp = 0
    for score in sorted(set(scores), reverse=True):
        tp += counts[score,1]
        fp += counts[score,0]
        if fp > max_fpr*neg:
            break
        objective = (2*tp/(pos+tp+fp), -fp, score)
        if objective > best:
            best, threshold = objective, score
    return threshold


def count_slices(truth, predictions, groups):
    totals, alerts = Counter(groups), Counter()
    for group, predicted in zip(groups, predictions, strict=True):
        alerts[group] += predicted
    if len(truth) != len(groups):
        raise ValueError("misaligned slices")
    return {k:dict(n=n, flagged=alerts[k], rate=alerts[k]/n) for k,n in sorted(totals.items())}
