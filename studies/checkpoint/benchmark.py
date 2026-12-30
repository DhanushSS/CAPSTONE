"""Paired simulation replay. Conditions are applied before observations enter the rules."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from checkpoint import E, INC, Packet, prepare, decide, S, U, invalid

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'previous'))
import experiment as old
from replay import signals,LINKS
from score_position import options,rand,streams
from motion import first_conflict,Reading

BATCH={'standard':(648000,300),'stop_start':(650000,200)}
MAIN='block_glitch'
CASES=(MAIN,'all_bias','track_drift','near_coupled','split','continuous','step',
       'time_error','ref_drift','both_drift','coherent','coherent_both')
GOOD=(MAIN,'all_bias','track_drift','near_coupled')
STREAMED=('untimed','bounded','prefix','calibrated','veto','optional_radio')
METHODS=('nominal','guard','two_sides',*STREAMED)
COLUMNS=('seed','second','link','condition','truth','initial','journal','reference_state',
         'veto_state','local','radio','low','high','bias_min','bias_max','prefix_state','prefix_low','prefix_high',*METHODS)
META=('seed','motion_sha','input_sha','checked_intervals','peak_mismatch_tenths','max_speed_step','stopped_ticks',
      'offset_blocks','swapped_blocks','positions_checked','calibration_checks')
TICKS=(10,20,30,40,50)


def verify():
    if not __debug__:
        raise ValueError('Assertions are required.')
    old.verify()
    for fn in ('design.sha256','analysis.sha256'):
        for row in (ROOT/fn).read_text().splitlines():
            digest,path=row.split('  ',1)
            if hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=digest:
                raise ValueError('File mismatch '+path)


def read_drive(folder,seed):
    raw=gzip.decompress((folder/f'{seed}.json.gz').read_bytes())
    d=json.loads(raw)
    assert d['seed']==seed
    return d,hashlib.sha256(raw).hexdigest()


def measurements(data):
    # New packet metadata is created only here. No actor identities or
    # generator labels are sent to the decision functions.
    seed=data['seed']
    make,near,glitches=signals(data)
    history=old.tracks(data,near)
    h=history['intact']
    history['slow']=tuple(Reading(None if r.x is None else r.x+100000*k,r.speed)
                            for k,r in enumerate(h,1))
    lag=streams(seed)[1]
    def sequence(label,m):
        rng=rand(seed,label)
        return [rng.randint(-m,m) for _ in range(1201)]
    ty=sequence('lat-track',E)
    py=sequence('lat-packet',E)
    jitter=sequence('guard-continuous',1000000)
    signs=rand(seed,'checkpoint-full')
    all_bias=[signs.choice((-1000000,1000000)) for _ in range(24)]
    offset=rand(seed,'review-block-glitch')
    draws=[offset.choice((-1000000,1000000)) if offset.random()<.01 else 0 for _ in range(24)]
    assert draws==glitches
    visible={}
    for source,forced,kind in [('base',[False]*24,'persistent'),('near',near,'coupled'),('split',near,'split')]:
        builder=options(data,forced)
        visible[source]=[None]+[builder(kind,k,k,'busy') for k in range(1,1201)]
    def vshift(name,k,b):
        if name=='all_bias':
            return all_bias[b]
        if name=='continuous':
            return jitter[k]
        if name=='step':
            return 400000 if (k-1)%50<25 else -400000
        if name in ('coherent','coherent_both'):
            return 1000000
        return 0 if name in ('near_coupled','split') else draws[b]
    def track_id(name):
        return {'near_coupled':'coupled','track_drift':'drift','both_drift':'drift','coherent_both':'slow'}.get(name,'intact')
    def xshift(name):
        return 200000 if name in ('ref_drift','both_drift') else 100000 if name in ('coherent','coherent_both') else 0
    def block(name,b):
        src={'near_coupled':'near','split':'split'}.get(name,'base')
        ref=[]
        anchors={}
        hist=history[track_id(name)]
        start=b*50
        for k in range(max(1,start),start+51):
            if hist[k-1].x is not None:
                moved=name=='near_coupled' and near[(k-1)//50]
                anchors[k-start]=(hist[k-1].x,ty[k]+3600000*int(moved))
        for k in range(start+1,start+51):
            p=visible[src][k]
            if p.reference is None:
                continue
            sample=k-int(lag[k]<.5)
            stamp=k if name=='time_error' else sample
            ref.append(Packet(k-start,stamp-start,p.packet_x+xshift(name)*sample,
                         py[k]+3600000*int(src=='near' and near[b]),p.reference+vshift(name,k,b)))
        return tuple(ref),anchors,vshift(name,start+1,b)
    def window(name,sec,link):
        b=(sec-1)//5
        case=name if name in ('near_coupled','split') else 'reference_ok'
        points,lat=make(sec,link,case)
        for i,p in enumerate(points):
            k=sec*10-7+i
            sample=k-int(lag[k]<.5)
            # The old track-only stress changes the motion branch alone, as
            # in its original protocol. Common drift also moves the vote track.
            if name in ('both_drift','coherent_both') and p.track_x is not None:
                p=p._replace(track_x=p.track_x+xshift(name)*k)
            if p.reference is not None:
                p=p._replace(reference=p.reference+vshift(name,k,b),packet_x=p.packet_x+xshift(name)*sample)
            points[i]=p
        return points,lat
    @lru_cache(None)
    def bridge(kind,t):
        return all(first_conflict(history[kind],t-1,side) is not None for side in (-1,1))
    return block,window,lambda case,t:bridge(track_id(case),t),sum(map(bool,draws)),sum(near)


def all_intervals(packets,anchors,cache):
    full=cache(packets,'block')
    conflict=any(abs(p.y)<=E and p.stamp in anchors and
             max(abs(p.x-anchors[p.stamp][0]),abs(p.y-anchors[p.stamp][1]))>2*E for p in packets)
    out={}
    for t in TICKS:
        prefix=cache(tuple(p for p in packets if p.slot<=t),'block')[t]
        reviewed=full[t]
        veto=invalid('track_conflict') if conflict else reviewed
        out[t]=(cache(packets,'untimed')[t],cache(packets,'bounded')[t],prefix,reviewed,veto,reviewed)
    return out


def evaluate(job):
    batch,seed=job
    d,sha=read_drive(ROOT/'data'/batch,seed)
    peak,count,_,_=old.check_motion(d)
    v=d['speeds']
    step=max(abs(a[j]-b[j]) for a,b in zip(v,v[1:]) for j in (0,1))
    assert step<=INC
    block,window,bridge,glitches,near=measurements(d)
    matches=checks=0
    rows=[]
    for b in range(24):
        cache=lru_cache(None)(prepare)
        for case in CASES:
            packets,anchors,bias=block(case,b)
            lookup={p.slot:p for p in packets}
            refs=all_intervals(packets,anchors,cache)
            if case in GOOD:
                assert all(refs[slot][3]==prepare_v for slot,prepare_v in
                           zip(TICKS,prepare(packets,'block')[10::10],strict=True))
            for k in TICKS:
                t=50*b+k
                sec=t//10
                e=refs[k]
                a,r,prefix,full,veto,_=e
                for link in LINKS:
                    prior=d['base'][link][sec-1][0]
                    points,lat=window(case,sec,link)
                    for i,q in enumerate(points):
                        logged=lookup.get(k-7+i)
                        if q.reference is None:
                            assert logged is None
                        else:
                            assert (q.reference,q.packet_x,lat[i][1])==(logged.speed,logged.x,logged.y)
                            matches+=1
                    journal,nominal,guard=old.decisions(prior,points,lat)
                    loc,radio=points[-1].local,points[-1].radio
                    legacy=(nominal==S,guard==S,guard==S or (nominal==S and bridge(case,t)))
                    calls=tuple(decide(journal,loc,radio,z,allow_missing_radio=(method=='optional_radio'))
                                 for z,method in zip(e,STREAMED,strict=True))
                    additions=tuple(int(journal==U and bool(x)) for x in (*legacy,*(x==S for x in calls)))
                    # Scoring is downstream from every decision.
                    y=d['base'][link][sec-1][1]
                    if case in GOOD:
                        assert not any(additions[3:]) or y==S
                        if link=='busy':
                            for estimate in e[:4]:
                                if estimate.state=='ok':
                                    assert estimate.low<=v[t][0]<=estimate.high
                                    assert estimate.bias_min<=bias<=estimate.bias_max
                                    checks+=1
                                else:
                                    assert estimate.state=='no_target_packets'
                    if case in ('continuous','step','ref_drift','both_drift','coherent','coherent_both'):
                        assert not (additions[3] or additions[4]) or y==S
                    assert not additions[-2] or additions[6]
                    rows.append((seed,sec,link,case,y,prior,journal,full.state,veto.state,
                                 loc,radio,full.low,full.high,full.bias_min,full.bias_max,
                                 prefix.state,prefix.low,prefix.high,*additions))
    return (seed,d['motion_sha'],sha,count,peak,step,sum(not vv[0] for vv in v[1:]),
                 glitches,near,matches,checks),rows


def run(dest,b,jobs):
    start,n=BATCH[b]
    dest.mkdir(parents=True,exist_ok=False)
    with (dest/'decisions.csv.gz').open('xb') as raw,gzip.GzipFile(filename='',mode='wb',
              fileobj=raw,compresslevel=5,mtime=0) as z,io.TextIOWrapper(z,newline='') as output,(
              dest/'drives.csv').open('x',newline='') as summary,ProcessPoolExecutor(max_workers=jobs) as pool:
        w=csv.writer(output,lineterminator='\n')
        m=csv.writer(summary,lineterminator='\n')
        w.writerow(COLUMNS)
        m.writerow(META)
        for i,(meta,rows) in enumerate(pool.map(evaluate,((b,r) for r in range(start,start+n))),1):
            assert meta[0]==start+i-1 and len(rows)==len(CASES)*240
            w.writerows(rows)
            m.writerow(meta)
            if i%25==0:
                print(b,i,'of',n,flush=True)


if __name__=='__main__':
    verify()
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('dest',type=Path)
    arg.add_argument('--jobs',type=int,choices=range(1,13),default=5)
    arg.add_argument('--batch',choices=['all',*BATCH],default='all')
    opt=arg.parse_args()
    for name in BATCH if opt.batch=='all' else [opt.batch]:
        run(opt.dest/name,name,opt.jobs)
