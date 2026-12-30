"""Direct, separate implementation of the temporal step, without importing the detector."""
import csv
import gzip
import hashlib
import itertools
import json
import random
import argparse
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parent


def history(data,kind):
    """Build x and local speed directly from the raw file and frozen PRNG scheme."""
    tag = 'vt-position-v1/'+str(data['seed'])+'/'
    noise, selection = random.Random(tag+'track'),random.Random(tag+'unavailable')
    result = [None]
    for k,(positions,events) in enumerate(zip(data['positions'],data['events'],strict=True)):
        err = noise.randint(-1_500_000,1_500_000) if selection.random()>=.1 else None
        if k==0:
            continue
        idx = 1+50*((k-1)//50)
        a,b = data['positions'][idx]
        swapped = kind=='coupled' and abs(a-b)<=6_000_000
        offset = 200_000*k if kind=='drift' else 0
        measured = None if err is None else positions[int(swapped)]+err+offset
        speed = events[1] if 0<=events[0]<=100*k+100 else None
        result.append((measured,speed))
    return result


def literal(values,t,d):
    """Enumerate all pairs from each candidate endpoint until a conflict is found."""
    for radius in range(1,51):
        outer = t+d*radius
        if not 1<=outer<=1200:
            break
        if values[outer][0] is None:
            continue
        total = 0
        for distance in range(1,radius+1):
            inner = outer-d*distance
            speed = values[inner+(d==1)][1]
            if speed is None:
                break
            total += speed
            if values[inner][0] is None:
                continue
            a,b = min(outer,inner),max(outer,inner)
            change = values[b][0]-values[a][0]
            excess = abs(change*10-total)-31_200_000-120_000*(b-a)
            if excess>0:
                return dict(radius=radius,a=a,b=b,dx=change,integral_tenths=total,
                            allowance_tenths=31_200_000+120_000*(b-a),excess_tenths=excess)
    return None


def one(job):
    batch, seed, requests = job
    f = ROOT/'data'/batch/f'{seed}.json.gz'
    data = json.loads(gzip.decompress(f.read_bytes()))
    channels = {}
    counts = {'unique_windows':len(requests),'calls':0,'bridges':0}
    examples = {}
    for (sec,kind),(l,r,n,example) in requests.items():
        if kind not in channels:
            channels[kind] = history(data,kind)
        track = channels[kind]
        t = sec*10
        left = literal(track,t,-1)
        right = literal(track,t,1)
        assert (left['radius'] if left else 0)==l, (seed,sec,kind,l,left)
        assert (right['radius'] if right else 0)==r, (seed,sec,kind,r,right)
        counts['calls']+=n
        counts['bridges']+=n*int(bool(left and right))
        if example:
            examples.setdefault(example,dict(seed=seed,second=sec,left=left,right=right))
    return counts,examples


def groups(folder,batch):
    with gzip.open(folder/'decisions.csv.gz','rt') as f:
        rows = csv.reader(f)
        next(rows)
        for seed,group in itertools.groupby(rows,key=lambda r:r[0]):
            args = {}
            for row in group:
                if row[7]!='shared' or row[8]!='unknown':
                    continue
                sec,link,case,y = int(row[1]),row[2],row[3],row[4]
                kind = 'coupled' if case=='near_coupled' else 'drift' if case=='track_drift' else 'intact'
                l,r = int(row[14]),int(row[15])
                key = sec,kind
                previous = args.get(key,(l,r,0,''))
                assert (l,r)==previous[:2]
                example = previous[3]
                if case=='block_glitch' and link=='busy':
                    if l and r and y=='shared':
                        example = 'recovered'
                    elif l and not r and y!='shared':
                        example = 'past_error_stopped'
                    elif not r and y=='shared':
                        example = 'still_withheld'
                args[key] = (l,r,previous[2]+1,example)
            yield batch,int(seed),args


def main():
    if not __debug__:
        raise ValueError('Enable assertions')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,nargs='?',default=ROOT/'results')
    parser.add_argument('--batch',choices=('archive','standard','braking','all'),default='all')
    parser.add_argument('--jobs',type=int,default=4)
    opt=parser.parse_args()
    with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
        for batch in ('archive','standard','braking') if opt.batch=='all' else (opt.batch,):
            folder = opt.folder/batch
            totals = {}
            examples = {}
            jobs = list(groups(folder,batch))
            assert len(jobs)==300
            for counts,subset in pool.map(one,jobs):
                for k,v in counts.items():
                    totals[k] = totals.get(k,0)+v
                for k,v in subset.items():
                    examples.setdefault(k,v)
            output = json.dumps({'counts':totals,'examples':examples},sort_keys=True,indent=2)+'\n'
            dest = folder/'independent.json'
            if dest.exists():
                assert dest.read_text()==output
            else:
                dest.write_text(output)
            print('Direct check passed', batch, totals, flush=True)


if __name__=='__main__':
    main()
