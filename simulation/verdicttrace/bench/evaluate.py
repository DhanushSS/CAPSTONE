"""Independent benchmark protocols. No timestamp joins between the two datasets."""
from collections import Counter
from math import inf, nextafter
from dataclasses import dataclass, field
from .data import can_data, cam_files, VEREMI, STOP
from .models import ByteModel, FEATURES, EXTENDED, fit_tree, tree_score, contextual_features
from .metrics import metrics, predict, calibrate_control, validation_cut, count_slices

BUDGET = .01


def can_benchmark(path):
    normal, scenario = can_data(path)
    if len(normal.frames) != 100000 or sum(normal.truth) or len(scenario.frames) != 43444:
        raise ValueError("unexpected pinned CAN release")
    train, calibration, clean = normal.frames[:70000],normal.frames[70000:85000],normal.frames[85000:]
    model = ByteModel(train)
    cut = calibrate_control([model.score(f) for f in calibration], BUDGET)
    tests = {}
    for name, classifier in (
            ("identifier_only",lambda f:int(f.channel not in model.bits)),
            ("byte_model",lambda f:int(model.score(f)>=cut))):
        flags = [classifier(f) for f in scenario.frames]
        tests[name] = {
            "calibration":metrics([0]*len(calibration), [classifier(f) for f in calibration]),
            "clean_test":metrics([0]*len(clean),[classifier(f) for f in clean]),
            "scenario":metrics(scenario.truth,flags),
            "by_category":count_slices(scenario.truth,flags,scenario.categories)}
    return dict(normal=len(normal.frames),scenario=len(scenario.frames),train=len(train),
                calibration=len(calibration), clean_test=len(clean), timestamp_reversals=scenario.reversals,
                adjacent_ties=scenario.adjacent_ties, timing_features=False,
                channel_count=len(model.bits), threshold=cut, policies=tests)


@dataclass
class Split:
    x: list
    y: list
    keys: list
    files: int
    # Local review routing only. This context is never a trained feature.
    routes: list = field(default_factory=list)

    @property
    def weights(self):
        # Equal total influence per broadcast, independent of recorded receiver count.
        frequencies = Counter(self.keys)
        return [1./frequencies[k] for k in self.keys]

    def describe(self):
        return {"receiver_files":self.files, "receptions":len(self.y),
                "positive":sum(self.y), "broadcasts":len(set(self.keys)),
                "history_available":sum(row[2] for row in self.x)}


def load_split(path, name, source=VEREMI):
    batch = Split([],[],[],0)
    for messages in cam_files(path, name, source):
        past, peaks = {}, {}
        batch.files += 1
        for obs, label, key in messages:
            batch.x.append(contextual_features(obs, past, peaks))
            batch.y.append(label)
            batch.keys.append(key)
            batch.routes.append((batch.files,obs.alias,obs.received_ns))
    if set(batch.y) != {0,1}:
        raise ValueError("both labels required")
    return batch


def disjoint(*batches):
    previous = set()
    for batch in batches:
        current = set(batch.keys)
        if previous & current:
            raise ValueError("repeated broadcast across partitions")
        previous.update(current)


def combined(left,right):
    """The variants share simulation keys. They must stay on the same side of each split."""
    return Split(left.x+right.x, left.y+right.y, left.keys+right.keys, left.files+right.files)


def mixed_cut(model, validations, budget=BUDGET):
    """Maximize mean scenario F1 with a separate validation false positive cap per scenario."""
    scores = [[tree_score(model,row) for row in v.x] for v in validations]
    boundaries = sorted({s for pool in scores for s in pool},reverse=True)
    best = None
    for cut in [nextafter(1.,inf)]+boundaries:
        stats = [metrics(v.y,predict(s,cut)) for v,s in zip(validations,scores)]
        if any(r["fpr"]>budget for r in stats):
            break
        objective = (sum(r["f1"] for r in stats)/len(stats), -sum(r["fp"] for r in stats), cut)
        if best is None or objective > best[0]:
            best = objective,cut,stats
    return best[1:]


def fit_radio(path, stop_path):
    train = load_split(path, "Train")
    validation = load_split(path,"Validation")
    disjoint(train,validation)
    # Fit two nested alternatives at identical settings. Only the second has history.
    trees, thresholds, cal = {}, {}, {}
    for name,width in (("current_only",2), ("with_history",len(FEATURES))):
        fitted = fit_tree([r[:width] for r in train.x], train.y, train.weights)
        trees[name] = fitted
        scores = [tree_score(fitted,r) for r in validation.x]
        thresholds[name] = validation_cut(validation.y, scores, BUDGET)
        cal[name] = metrics(validation.y,predict(scores,thresholds[name]))
    s_train, s_val = load_split(stop_path,"Train",STOP),load_split(stop_path,"Validation",STOP)
    training_pool,validation_pool = combined(train,s_train),combined(validation,s_val)
    disjoint(training_pool,validation_pool)
    mixed_calibration = {}
    for name,width,d,min_n in (("both_scenarios",len(FEATURES),4,100),
                               ("five_seconds",len(EXTENDED),6,40)):
        tree = fit_tree([row[:width] for row in training_pool.x],training_pool.y,training_pool.weights,
                        depth=d,min_rows=min_n)
        threshold,by_domain = mixed_cut(tree,[validation,s_val])
        trees[name] = tree
        thresholds[name] = threshold
        cal[name] = by_domain[0]
        mixed_calibration[name] = by_domain[1]
    # Exploratory manual review. This is never counted as an automatic alert.
    review_cut,check = mixed_cut(trees["five_seconds"], [validation,s_val], .02)
    review_cut = min(review_cut,thresholds["five_seconds"])
    information = dict(train=train.describe(),validation=validation.describe(),
                       stop_train=s_train.describe(),stop_validation=s_val.describe(),
                       combined_unique_train=len(set(training_pool.keys)),
                       combined_unique_validation=len(set(validation_pool.keys)),
                       mixed_stop_calibration=mixed_calibration, review_validation=check)
    frozen = dict(feature_order=list(EXTENDED), trees=trees, thresholds=thresholds,review_cut=review_cut)
    return frozen, information, cal, training_pool, validation_pool


def radio_benchmark(path, stop_path, extra=()):
    frozen, information, cal, train, validation = fit_radio(path,stop_path)
    # The entire set of thresholds is fixed before any test files are opened.
    test = load_split(path, "Test")
    disjoint(train,validation,test)
    policies = score_radio(test, frozen)
    for name, value in policies.items():
        value["validation"] = cal[name]
    summary = dict(**information, test=test.describe(),
                   cross_partition_broadcast_overlap=0, policies=policies)
    summary["transfer"] = {}
    seen_tests = {"highway":set(test.keys)}
    for key,other_path,source in [("stop",stop_path,STOP),*extra]:
        target = load_split(other_path, "Test", source)
        disjoint(train,validation,target)
        overlap = len(set(test.keys).intersection(target.keys))
        summary["transfer"][key] = dict(test=target.describe(),
              source_test_key_overlap=overlap, train_validation_key_overlap=0,
              test_overlap={k:len(keys.intersection(target.keys)) for k,keys in seen_tests.items()},
              policies=score_radio(target, frozen))
        seen_tests[key] = set(target.keys)
        del target
    return summary, frozen


def score_radio(test, frozen):
    policies = {}
    weights = test.weights
    trees, thresholds = frozen["trees"], frozen["thresholds"]
    for name, model in trees.items():
        scores = [tree_score(model,r) for r in test.x]
        predicted = predict(scores, thresholds[name])
        policies[name] = {
            "threshold": thresholds[name],
            "test":metrics(test.y,predicted),
            "broadcast_weighted":metrics(test.y,predicted,weights),
            "history_strata":{}}
        if name=="five_seconds":
            inclusive=predict(scores,frozen["review_cut"])
            policies[name]["review_inclusive"]=metrics(test.y,inclusive)
            policies[name]["queued_only"]=sum(inclusive)-sum(predicted)
            mask=[bool(b and not a) for a,b in zip(predicted,inclusive)]
            bundles=bundle_review(test.routes,mask)
            policies[name]["bundles"]=describe_bundles(bundles,test.y)
        for flag in (0,1):
            ids = [i for i,row in enumerate(test.x) if row[2]==flag]
            if ids:
                policies[name]["history_strata"][str(flag)] = metrics(
                    [test.y[i] for i in ids],[predicted[i] for i in ids])
    return policies


def bundle_review(routes,mask):
    """Bundle only consecutive queued observations, locally and without labels.

    Close after a non-queued item, a gap above two seconds, a change in
    receiver or alias, or ten seconds of total span. Retain every evidence index.
    """
    active={}
    groups=[]
    for i,((receiver,alias,t),queue) in enumerate(zip(routes,mask,strict=True)):
        key=(receiver,alias)
        if not queue:
            active.pop(key,None)
            continue
        previous=active.get(key)
        if previous is not None and t<previous[1]:
            raise ValueError("non-monotone receiver time")
        if previous is None or t-previous[1]>2_000_000_000 or t-previous[0]>10_000_000_000:
            groups.append([i])
            active[key]=(t,t,len(groups)-1)
        else:
            groups[previous[2]].append(i)
            active[key]=(previous[0],t,previous[2])
    return groups


def describe_bundles(groups,labels):
    """Labels are consulted only after membership is locked."""
    counts=Counter()
    for group in groups:
        positives=sum(labels[i] for i in group)
        counts["all_negative" if positives==0 else
               "all_positive" if positives==len(group) else "mixed"]+=1
    return dict(cases=len(groups),items=sum(map(len,groups)),
                largest=max(map(len,groups),default=0),all_negative=counts["all_negative"],
                all_positive=counts["all_positive"],mixed=counts["mixed"])
