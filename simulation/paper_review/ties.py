"""Post hoc sensitivity of equal-volume error counts to the ordering of tied cases."""
from collections import defaultdict
from pathlib import Path
import gzip, json, math
here=Path(__file__).resolve().parent

def quantiles(pop, err, draws):
    # With a uniform ordering within the last confidence bin the number of
    # mistakes drawn is hypergeometric. Use log weights to avoid overflow.
    def choose(n,k):
        return math.lgamma(n+1)-math.lgamma(k+1)-math.lgamma(n-k+1)
    vals=range(max(0,draws-pop+err),min(err,draws)+1)
    weights=[choose(err,x)+choose(pop-err,draws-x) for x in vals]
    peak=max(weights)
    cdf,total=[],0
    for w in weights:
        total += math.exp(w-peak)
        cdf.append(total)
    return [next(x for x,w in zip(vals,cdf) if w>=p*total) for p in [.025,.975]]

def recompute(rows,key,n,observed):
    valid=sorted((r for r in rows if r["eligible"]),key=lambda r:(-r["pred"][key][1],r["tie"]))
    cut=valid[n-1]["pred"][key][1]
    before=[r for r in valid if r["pred"][key][1]>cut]
    at=[r for r in valid if r["pred"][key][1]==cut]
    def errors(a):return sum(x["pred"][key][0]!=x["truth"] for x in a)
    fixed,draws,e=errors(before),n-len(before),errors(at)
    assert errors(valid[:n])==observed and 1<=draws<=len(at)
    return dict(observed=observed,cutoff=cut,tied=len(at),tied_errors=e,selected_ties=draws,
                fixed_errors=fixed,expected_errors=round(fixed+draws*e/len(at),3),
                tie_interval=[fixed+x for x in quantiles(len(at),e,draws)])

def main():
    groups=defaultdict(list)
    with gzip.open(here/"predictions.jsonl.gz") as f:
        for raw in f:
            r=json.loads(raw)
            groups[r["split"]].append(r)
    main_results=json.loads((here/'additional.json').read_bytes())['comparisons']
    stats={k:{m:recompute(rows,m,len(rows)//4,v["equal_errors"]) for m,v in main_results[k]["metrics"].items()} for k,rows in groups.items()}
    data=json.dumps(stats,indent=2,sort_keys=True)+'\n'
    path=here/'ties.json'
    if path.exists():assert json.loads(path.read_bytes())==stats
    path.write_text(data)
    for k,v in stats['new_transfer'].items():
        print(k,v['observed'],v['expected_errors'],v['tie_interval'])
if __name__=='__main__':
    main()
