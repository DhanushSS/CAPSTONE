"""Seeded, headless SUMO longitudinal traces. No real vehicle interfaces."""
from __future__ import annotations
import json, os, random, subprocess, tempfile, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET
from collections import Counter
import csv, gzip, io, hashlib, math

ROADS=('signals','express')
N=120
FIRST={'signals':602000,'express':604000}
COLUMNS=['road','seed','tick','a_speed','a_accel','b_speed','b_accel']
def rnd(seed,tag):
    return random.Random(f'vt-sumo-1:{seed}:{tag}')
def sim(command,folder,args):
    import sumo
    main=Path(sumo.__file__).parent
    binpath=main/'bin'/(command+('.exe' if os.name=='nt' else ''))
    exe=str(binpath) if binpath.exists() else shutil.which(command)
    if not exe:raise RuntimeError('Install the pinned eclipse-sumo package')
    proc=subprocess.run([exe,*args],cwd=folder,text=True,capture_output=True,
        env=dict(os.environ,SUMO_HOME=str(main)),timeout=60)
    if proc.returncode:raise RuntimeError((proc.stderr+proc.stdout)[-2000:])
    return proc.stdout,proc.stderr
def emit(path,root):
    ET.ElementTree(root).write(path,encoding='utf-8')
def add(node,kind,**attrs):
    return ET.SubElement(node,kind,{k:str(v) for k,v in attrs.items()})
def build(folder,road):
    folder.mkdir(parents=True,exist_ok=True)
    nodes=ET.Element('nodes')
    edges=ET.Element('edges')
    signals=road=='signals'
    span=270 if signals else 565
    limits=(13.89,16.67,11.11,13.89) if signals else (29.17,23.61,32.50,20.83)
    for i in range(15):
        light=signals and 0<i<14
        add(nodes,'node',id=f'n{i}',x=i*span,y=0,type='traffic_light' if light else 'priority')
        if i>0:
            add(edges,'edge',id=f'e{i-1}',**{'from':f'n{i-1}','to':f'n{i}'},speed=limits[(i-1)%4],numLanes=1,priority=2)
        if light:
            add(nodes,'node',id=f'b{i}',x=i*span,y=-125)
            add(nodes,'node',id=f't{i}',x=i*span,y=125)
            for k,x,y in [('in',f'b{i}',f'n{i}'),('out',f'n{i}',f't{i}')]:
                add(edges,'edge',id=f'{k}{i}',**{'from':x,'to':y},speed=11.11,numLanes=1,priority=1)
    emit(folder/'nodes.xml',nodes)
    emit(folder/'edges.xml',edges)
    opts=['-n','nodes.xml','-e','edges.xml','-o','net.xml','--no-turnarounds','true','--xml-validation','never']
    if signals:opts+=['--tls.cycle.time','52','--tls.half-offset',','.join('n'+str(i) for i in range(2,14,2))]
    _,msg=sim('netconvert',folder,opts)
    if msg.strip():raise ValueError(msg[:500])
    return (folder/'net.xml').resolve()
def routes(road,seed):
    r=rnd(seed,'traffic')
    rs=ET.Element('routes')
    model='Krauss' if road=='signals' else 'IDM'
    add(rs,'vType',id='cars',carFollowModel=model,accel='2.5',decel='4.5',tau='1.3',sigma='0.45',speedDev='0.0',maxSpeed='35')
    add(rs,'route',id='main',edges=' '.join(f'e{i}' for i in range(14)))
    depart=0
    for actor in ['lead','a','middle','b','rear']:
        if actor!='lead':depart+=r.randint(32,78)
        add(rs,'vehicle',id=actor,type='cars',route='main',depart=f'{depart/10:.1f}',departSpeed='max',
            speedFactor=f'{r.uniform(.75,1.09):.6f}')
    if road=='signals':
        for i in range(1,14):
            flow=add(rs,'flow',id=f'side{i}',type='cars',begin='32',end='166',period=f'{r.uniform(10.,21.):.1f}')
            add(flow,'route',edges=f'in{i} out{i}')
    return rs
def drive(network,road,seed):
    with tempfile.TemporaryDirectory() as name:
        tmp=Path(name)
        emit(tmp/'vehicles.xml',routes(road,seed))
        args=['-n',str(network),'-r','vehicles.xml','--seed',str(seed),'--end','165.1','--step-length','0.1',
              '--fcd-output','states.xml','--fcd-output.acceleration','true','--device.fcd.explicit','a,b',
              '--fcd-output.attributes','id,speed,acceleration','--precision','6','--no-step-log','true',
              '--xml-validation','never','--time-to-teleport','-1','--collision-output','collisions.xml']
        _,stderr=sim('sumo',tmp,args)
        if ET.parse(tmp/'collisions.xml').find('.//collision') is not None:raise ValueError(f'collision in {seed}')
        if stderr.strip():raise ValueError(f'{seed}: {stderr[:400]}')
        rows=[]
        for rec in ET.parse(tmp/'states.xml').iterfind('timestep'):
            k=int(round(float(rec.get('time'))*10))-450
            if k<0:continue
            actors={car.get('id'):car for car in rec if car.get('id') in ('a','b')}
            if len(actors)!=2 or k!=len(rows):raise ValueError(f'trace gap in {seed}, {k} {actors}')
            a,b,c,d=[float(actors[who].attrib[f]) for who in ('a','b') for f in ('speed','acceleration')]
            if not all(math.isfinite(x) for x in (a,b,c,d)) or min(a,c)<0:raise ValueError('invalid motion')
            rows.append((k,a,b,c,d))
        if len(rows)!=1201:raise ValueError('incomplete run')
        return rows
def save(path,header,rows):
    with open(path,'xb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',compresslevel=5,mtime=0) as g,io.TextIOWrapper(g,encoding='utf-8',newline='') as dest:
        w=csv.writer(dest,lineterminator='\n')
        w.writerow(header);w.writerows(rows)
def generate(dest,jobs=4):
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        version=sim('sumo',folder,['--version'])[0].splitlines()[0]
        if not version.endswith('1.26.0'):raise RuntimeError(version)
        networks={r:build(folder/r,r) for r in ROADS}
        def one(meta):
            road,seed=meta
            return drive(networks[road],road,seed)
        def data():
            for road in ROADS:
                todo=[(road,FIRST[road]+i) for i in range(N)]
                with ThreadPoolExecutor(max_workers=jobs) as pool:
                    for (r,seed),samples in zip(todo,pool.map(one,todo)):
                        for s in samples:yield (r,seed,*s)
                print(road,N,'SUMO runs finished',flush=True)
        save(dest/'motion.csv.gz',COLUMNS,data())
def read_motion(path):
    with gzip.open(path,'rt') as f:
        r=csv.reader(f)
        assert next(r)==COLUMNS
        for road in ROADS:
            for i in range(N):
                seed=FIRST[road]+i
                arr=[]
                for tick in range(1201):
                    a,b,c,*d=next(r)
                    assert (a,int(b),int(c),len(d))==(road,seed,tick,4)
                    arr.append((tick,*map(float,d)))
                yield road,seed,arr
        assert next(r,None) is None
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as temp:
        for r in ROADS:
            net=build(Path(temp)/r,r)
            x=drive(net,r,114 if r=='signals' else 115)
            print(r,len(x),min(t[1] for t in x),max(t[1] for t in x),x[:2])
