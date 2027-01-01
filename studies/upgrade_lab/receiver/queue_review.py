"""Bound the review queue without discarding a single alert or changing delivery."""
from dataclasses import dataclass
from pathlib import Path
import sys,json,hashlib,csv
from policy import NS

@dataclass(frozen=True,slots=True)
class Ticket:
    number:int
    first_receipt:int
    opened_ns:int

class ReviewQueue:
    """One per receiver. Open on the first alert, link later alerts as they arrive."""
    def __init__(self):
        self.tracks={}
        self.last=-1
        self.counter=self.receipts=self.sweep=0

    def observe(self,alias,sent,received,alert):
        if not (0<=sent<=received and self.last<=received and isinstance(sent,int) and isinstance(received,int)):
            raise ValueError('Invalid timestamp')
        self.last=received
        self.receipts+=1
        if received>=self.sweep:
            self.tracks={k:v for k,v in self.tracks.items() if received-v[1]<=2_500_000_000}
            self.sweep=received+NS
        prior=self.tracks.pop(alias,None)
        ticket=None
        if prior:
            s,t,old=prior
            if (20_000_000<=sent-s<=2_500_000_000 and 0<received-t<=2_500_000_000
                    and received-old.opened_ns<=5*NS):
                ticket=old
        if alert and ticket is None:
            self.counter+=1
            ticket=Ticket(self.counter,self.receipts,received)
        if ticket is not None:self.tracks[alias]=(sent,received,ticket)
        return ticket if alert else None

def group(meta,alarms):
    rx=-1
    cases={}
    for i,((r,k,s,t),a) in enumerate(zip(meta,alarms,strict=True)):
        if r!=rx:
            if r<=rx:raise ValueError('Expected contiguous receiver files')
            rx=r
            queue=ReviewQueue()
        ticket=queue.observe(k,s,t,a)
        if ticket:
            bucket=cases.setdefault((r,ticket.number),[])
            assert not bucket or (0<t-meta[bucket[-1]][3] and t-meta[bucket[0]][3]<=5*NS)
            bucket.append(i)
    return list(cases.values())

def run(cache,dest):
    import numpy as np
    from evaluate import rules,contexts,save
    cuts=json.loads((dest/'cuts.json').read_text())
    reports=[]
    for m in json.loads((cache/'manifest.json').read_text()):
        with np.load(cache/m['file']) as z:
            meta,p,y,v=z['meta'],z['p'],z['y'],z['speed']
        flags=rules(p,contexts(meta,v,p),cuts)
        alarm=flags['dual']
        ids=group(meta.tolist(),alarm.tolist())
        assert sorted(i for bucket in ids for i in bucket)==np.flatnonzero(alarm).tolist()
        positive=benign=mixed=priority=0
        for indices in ids:
            n=sum(bool(y[i]) for i in indices)
            positive+=int(n==len(indices))
            benign+=int(n==0)
            mixed+=int(0<n<len(indices))
            priority+=int(any(flags['onset'][i] for i in indices))
        assert positive+benign+mixed==len(ids)
        reports.append(dict(**{k:v for k,v in m.items() if k not in ('file','cut')},
            alerts=int(alarm.sum()),benign_alerts=int((alarm&~y).sum()),cases=len(ids),
            only_labelled=positive,only_benign=benign,mixed=mixed,priority_cases=priority,
            peak_case_size=max(map(len,ids)),reduction=1-len(ids)/int(alarm.sum()),
            membership_sha256=hashlib.sha256(json.dumps(ids,separators=(',',':')).encode()).hexdigest()))
    save(dest/'queue.csv',reports)
    cp=dest/'checkpoint.json'
    d=json.loads(cp.read_text())
    d['files']['queue.csv']=hashlib.sha256((dest/'queue.csv').read_bytes()).hexdigest()
    cp.write_text(json.dumps(d,indent=2)+'\n')
    print('Review queue membership verified',len(reports))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertions enabled')
    run(Path(sys.argv[1]),Path(sys.argv[2]))
