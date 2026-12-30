"""Two adjacent straight but disconnected lanes. y separation is fixed by construction."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse,tempfile
from generate import traffic,verify,ROOT,digest,ET,one
def network(folder):
    folder.mkdir()
    nodes=ET.Element('nodes')
    edges=ET.Element('edges')
    limits=(29.17,23.61,32.50,20.83)
    for prefix,y in [('a',0),('b',3.6)]:
        for i in range(15):
            traffic.add(nodes,'node',id=f'{prefix}{i}',x=i*565,y=y,type='priority')
            if i:
                traffic.add(edges,'edge',**{'id':f'{prefix}e{i-1}','from':f'{prefix}{i-1}','to':f'{prefix}{i}'},
                           speed=limits[(i-1)%4],numLanes=1,priority=2)
    traffic.emit(folder/'nodes.xml',nodes);traffic.emit(folder/'edges.xml',edges)
    opts=['-n','nodes.xml','-e','edges.xml','-o','net.xml','--no-turnarounds','true','--xml-validation','never']
    _,msg=traffic.sim('netconvert',folder,opts)
    if msg.strip():raise ValueError(msg[:500])
    p=folder/'net.xml'
    net=ET.parse(p)
    def lane_y(axis,j):
        coords=net.find(f"edge[@id='{axis}e{j}']/lane").attrib['shape'].split()
        vals={round(float(q.split(',')[1])*1e6) for q in coords}
        assert len(vals)==1
        return vals.pop()
    for j in range(14):assert lane_y('b',j)-lane_y('a',j)==3600000
    return p.resolve()
def vehicles(seed):
    g=traffic.rnd(seed,'parallel')
    low=g.uniform(.78,.94)
    high=low+g.uniform(.016,.088)
    catch=g.uniform(48,162)
    offset=round(catch*(1-low/high),1)
    order=('a','b') if g.random()<.5 else ('b','a')
    rs=ET.Element('routes')
    traffic.add(rs,'vType',id='cars',carFollowModel='IDM',accel='2.5',decel='4.5',tau='1.3',sigma='0.45',speedDev='0.0',maxSpeed='35')
    for who in order:traffic.add(rs,'route',id='r'+who,edges=' '.join(f'{who}e{i}' for i in range(14)))
    for who,at,v in zip(order,[0,offset],[low,high]):
        traffic.add(rs,'vehicle',id=who,type='cars',route='r'+who,depart=f'{at:.1f}',departSpeed='max',speedFactor=f'{v:.6f}')
    return rs
def generate_parallel(dst,jobs=6,final=False):
    verify()
    assert digest((ROOT/'PARALLEL_PLAN.md').read_bytes())=='d360a1bf3cef67fc19201398c5704a68676147f82a3c86f3de776df8ba3cb2b4'
    if final:
        assert digest((ROOT/'EXCLUSION_PLAN.md').read_bytes())=='27aa2e391f5396789e640a322bfe05d5a9f97cff8247b5229328c2c3cdb9d493'
    seeds=range(630000,630300) if final else range(628000,628200)
    dst.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as td:
        assert traffic.sim('sumo',Path(td),['--version'])[0].splitlines()[0].endswith('1.26.0')
        net=network(Path(td)/'lanes')
        items=[(net,'express','parallel',s,dst) for s in seeds if not (dst/f'{s}.json.gz').exists()]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for j,_ in enumerate(pool.map(one,items),1):
                if j%40==0:print(j,'parallel runs',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path);p.add_argument('--jobs',type=int,default=6)
    p.add_argument("--final",action="store_true")
    opt=p.parse_args()
    generate_parallel(opt.cache.resolve(),opt.jobs,opt.final)
