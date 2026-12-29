"""Post hoc collisions among *observable* histories in the first experiment.

This counts equally weighted warning-label errors for deterministic forced binary
decisions. It does not estimate errors for a policy that abstains or for delivery.
"""
from collections import Counter,defaultdict
from .motion import Sample, visible, EVENT_MS, CUTOFF_MS


def collision_summary(rows, *, selected=False, votes=False):
    groups = defaultdict(list)
    absent = 0
    for r in rows:
        histories = []
        for k in ("local","radio"):
            obs = tuple(Sample(**x) for x in r[k])
            histories.append(visible(obs) if selected else
                 tuple(sorted((x for x in obs if x.t<=EVENT_MS and x.seen<=CUTOFF_MS),
                              key=lambda x:(x.t,x.seen))))
        if not histories[1] or histories[1][-1].t != EVENT_MS:
            absent+=1
            continue
        vote = None
        if votes:
            if not r["fleet"]:
                raise ValueError("an unsigned run has no vote status")
            vote = r["fleet"]["verdict"]["status"]
        # Compare within the same drive and axis only. Exclude the event ID,
        # answer key, channel schedule, policy, receipt contents and post-cutoff data.
        key = (r["group"],r["axis"],*histories,vote)
        groups[key].append(r["truth"])
    errors = cases = 0
    mixed = Counter()
    for members in groups.values():
        valid = sum(t["validity"]=="valid" for t in members)
        invalid = len(members)-valid
        if valid and invalid:
            errors += min(valid,invalid)
            cases += len(members)
            mixed[" + ".join(sorted(t["family"] for t in members))]+=1
    return dict(eligible=len(rows)-absent,no_current=absent,sets=len(groups),
                mixed_sets=sum(mixed.values()),cases_in_mixed_sets=cases,
                forced_errors=errors,examples=dict(mixed))


def analyze(rows):
    out = {"all":collision_summary(rows),"selected":collision_summary(rows,selected=True)}
    if rows[0]["fleet"]:
        out["all_votes"] = collision_summary(rows,votes=True)
        out["selected_votes"] = collision_summary(rows,selected=True,votes=True)
    return out
