"""Replay an offline receiver file with the two-window policy in review-only mode."""
import argparse,json,math,sys
from pathlib import Path
from motion import Motion,get_features
from predict import predict
from policy import DualWindow,Action
from delivery import run_receiver
from queue_review import ReviewQueue
ROOT=Path(__file__).resolve().parent

def finite(x):
    if type(x) not in (int,float) or not math.isfinite(x):raise ValueError('Expected finite numbers')
    return float(x)

def decode(row):
    ts,tr,alias=row['sendTime'],row['rcvTime'],row['sender_alias']
    if not all(type(x) is int and x>=0 for x in (ts,tr,alias)):
        raise ValueError('Use integer nanoseconds and nonnegative integer aliases')
    state=row['sender']
    pos=state['pos']
    if isinstance(pos,str):pos=[float(x) for x in pos.split(',')]
    if len(pos)!=3:raise ValueError('Expected x, y, z')
    x,y,_=map(finite,pos)
    return Motion(tr,ts,alias,finite(state['spd']),finite(state['acl']),x,y)

def replay(rows,model,stream):
    if not isinstance(rows,list):raise ValueError('One JSON array per receiver')
    if model['schema']!=1 or model['input_count']!=26 or len(model['trees'])!=100:
        raise ValueError('Unexpected model format')
    engine=DualWindow()
    queue=ReviewQueue()
    past,peaks,history,dwell={},{},{},{}
    decisions=[]
    for i,row in enumerate(rows,1):
        try:
            obs=decode(row)
            vec=get_features(obs,past,peaks,history,dwell)
            value=predict(model,vec)
            decision=engine.observe(obs.alias,obs.sent_ns,obs.received_ns,obs.speed,value)
            flag=decision.action==Action.REVIEW
            ticket=queue.observe(obs.alias,obs.sent_ns,obs.received_ns,flag)
        except (ValueError,KeyError,TypeError,OverflowError) as exc:
            raise ValueError(f'Invalid input row {i}: {exc}') from exc
        decisions.append('review' if flag else 'allow')
        item=dict(receipt=i,score=round(value,8),action=decisions[-1],reason=decision.reason,
                  case=ticket.number if ticket else None)
        print(json.dumps(item),file=stream)
    stats=run_receiver(decisions)
    return dict(**stats,cases=queue.counter)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('input',nargs='?',type=Path,default=ROOT/'example.json')
    args=a.parse_args()
    if args.input==ROOT/'example.json':
        print('Illustrative synthetic receiver trace. Excluded from all benchmark results.',file=sys.stderr)
    print(json.dumps(replay(json.loads(args.input.read_text()),json.loads((ROOT/'model.json').read_text()),sys.stdout)),file=sys.stderr)
