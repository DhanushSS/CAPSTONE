"""Independent raw-count check for the two-lane follow-up. Standard Python only."""
from pathlib import Path
from collections import defaultdict,Counter
import gzip,csv,json
CASES=('reference_ok','blocks','near_target','near_coupled','split','overstated')
NAMES=('review','journal','prior','aligned','two_axes','one','three')
HEAD=('seed','second','link','condition','target_window','truth',*NAMES)
def summarize(d):
    drives=list(csv.DictReader((d/'drives.csv').open()))
    assert len(drives)==300==len({r['motion_hash'] for r in drives})
    assert [int(r['seed']) for r in drives]==list(range(630000,630300))
    blocks=sum(int(r['target_blocks']) for r in drives)
    flags={};scores=defaultdict(lambda:defaultdict(Counter))
    with gzip.open(d/'decisions.csv.gz','rt') as f:
        src=csv.reader(f);header=next(src)
        names=list(NAMES)
        assert header[6:]==names
        for seed in range(630000,630300):
            for second in range(1,121):
                truth=None
                for link in ['busy','clear']:
                    baseline=None
                    for case in CASES:
                        r=next(src)
                        assert r[:4]==[str(seed),str(second),link,case]
                        flag=int(r[4]);assert flag==flags.setdefault((seed,(second-1)//5),flag)
                        y,b=r[5:7]
                        if truth is None:truth=y
                        if baseline is None:baseline=b
                        assert truth==y and baseline==b
                        if b!='unknown':assert set(r[6:])=={b}
                        if case=='near_target':target=r[6:9]
                        elif case in ('near_coupled','split','overstated'):assert target==r[6:9]
                        if r[-1]!='unknown':assert r[-1]==r[-2]
                        if r[-2]!='unknown':assert r[-2]==r[-3]
                        if r[-3]!='unknown' and b=='unknown' and r[7]!='outage':assert r[-3]=='shared'
                        for part in ('all','selected') if flag else ('all',):
                            group=scores['/'.join([case,link,part])]
                            for k,p in zip(names,r[6:]):
                                c=group[k];c['n']+=1
                                c['answers']+=int(p!='unknown')
                                c['errors']+=int(p!='unknown' and p!=y)
                                c['added']+=int(p!='unknown' and b=='unknown')
                                c['wrong']+=int(p!='unknown' and b=='unknown' and p!=y)
                                c['shared']+=int(p=='shared' and b=='unknown')
        assert next(src,None) is None
    assert sum(flags.values())==blocks
    assert all(sum(flags[int(r['seed']),i] for i in range(24))==int(r['target_blocks']) for r in drives)
    return dict(affected=sum(int(r['target_blocks'])>0 for r in drives),blocks=blocks,tables=scores)
if __name__=='__main__':
    d=Path(__file__).resolve().parent/'fresh_results'
    doc=summarize(d)
    assert json.loads((d/'summary.json').read_text())==doc
    print('Verified 300 new parallel drives and 432,000 paired rows.')
