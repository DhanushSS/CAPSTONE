"""Replay a fixed, checksum-pinned prefix from each 07:00 simulated Test split."""
from hashlib import sha256
import json,re,struct,sys,zlib
from pathlib import Path
from urllib.request import Request,urlopen
from prepare import fit,load_scene,save,TEST,SOURCES,data
from policy import BASE

# Published record 19665762, outer ZIP sizes, byte offsets of the stored Test members
# from each outer central directory, SHA-256 of the first 24 MiB of that member.
SIZE=24*1024**2
PINS={
 'feignedBraking':('dense_braking',890894586,249410667,'4c6d282bdc7d714d4cf51db48752f4812dcbf83d3706d7560b417564e7ad35a8'),
 'suddenStop':('dense_stop',882455737,246046338,'cccd1f3b400ccaa626b09f91f00cd3ea6ad0843a954f03c61ca625d7e0dfa4fe'),
 'urban_feignedBraking':('rush_braking', 1037562552, 229216830, '42b9f1750581a03e3376cd1a3b6987d7d088897282fbc707f65c805be4a683be'),
 'urban_suddenStop':('rush_stop', 1016455133, 221630006, '299c7ee6e28cfc86476dc9f7c9e607ae3fb94d6c1a1b1d980927d41d9e2314a2')
}

def get(folder,scenario):
    name=('InTAS_urban_7_'+scenario[6:] if scenario.startswith('urban_') else 'InTAS_highway_7_'+scenario)
    _,total,pos,digest=PINS[scenario]
    path=folder/(name+'.prefix')
    if path.exists():
        buf=path.read_bytes()
    else:
        url='https://zenodo.org/records/19665762/files/'+name+'.zip?download=1'
        end=pos+SIZE+4095
        req=Request(url,headers={'Range':f'bytes={pos}-{end}','User-Agent':'VerdictTrace academic comparison v1'})
        with urlopen(req,timeout=150) as r:
            if (r.status!=206 or not r.geturl().startswith('https://') or
                r.headers['Content-Range']!=f'bytes {pos}-{end}/{total}'):
                raise ValueError('Expected HTTPS byte range')
            head=r.read(30)
            n,m=struct.unpack_from('<HH',head,26)
            assert head[:4]==b'PK\x03\x04' and head[8:10]==b'\0\0' and 30+n+m<=4096
            assert r.read(n).decode()==name+'/Test/'+name+'.zip'
            r.read(m)
            buf=r.read(SIZE)
    if len(buf)!=SIZE or sha256(buf).hexdigest()!=digest:raise ValueError('Unexpected sample digest')
    if not path.exists():
        with path.open('xb') as f:f.write(buf)
    return buf

def complete(buf):
    start=0
    files={}
    while start+30<=len(buf):
        tag,vs,flags,method,tm,dt,crc,length,size,n,m=struct.unpack_from('<4s5H3I2H',buf,start)
        assert tag==b'PK\x03\x04' and not flags&9 and method==8 and 0<size<=512*1024**2
        off=start+30+n+m
        if off+length>len(buf):break
        filename=buf[start+30:start+30+n].decode().replace('\\','/').split('/')[-1]
        assert re.fullmatch(r'veh_\d+\.json',filename) and filename not in files
        raw=zlib.decompress(buf[off:off+length],-15)
        assert len(raw)==size and zlib.crc32(raw)==crc
        files[filename]=(off,length)
        start=off+length
    if not files:raise ValueError('No complete receiver files')
    return [files[key] for key in sorted(files)]

def messages(buf,selection):
    for off,length in selection:
        yield data.ordered_messages(json.loads(zlib.decompress(buf[off:off+length],-15)))

def run(folder,dest):
    path=dest/'manifest.json'
    rows=[m for m in json.loads(path.read_text()) if m['split']!='Transfer']
    assert len(rows)==22
    payload={s:get(folder,s) for s in PINS}
    selected={s:complete(b) for s,b in payload.items()}
    print('Receiver files', {s:len(v) for s,v in selected.items()},flush=True)
    model,cut,known,validation=fit(folder)
    assert cut==BASE
    del validation
    for src in SOURCES:
        for stream in data.cam_files(folder/src.filename,'Test',src):
            known.update(k for _,_,k in stream)
    coverage={}
    highway=set()
    for scenario,buf in payload.items():
        scene=PINS[scenario][0]
        sel=selected[scenario]
        for j,e,seed in TEST:
            x,y,k,m=load_scene(folder,None,'Test',j,seed,e,messages(buf,sel))
            assert known.isdisjoint(k)
            assert y.any() and (~y).any()
            save(dest,rows,{},cut,'Transfer',scene,j,e,seed,model(x),y,k,m,x[:,0])
            coverage[scene]=dict(scenario=scenario.removeprefix("urban_"),receiver_files=len(sel),bytes=len(buf),
                sha256=sha256(buf).hexdigest(),observations=len(y),broadcasts=len(set(k)),
                shared_keys_with_0200=len(known.intersection(k)))
            if scenario.startswith('urban_'):
                coverage[scene]['shared_with_highway_0700']=len(highway.intersection(k))
            else:
                highway.update(k)
            del x,y,k,m
    (dest/'coverage.json').write_text(json.dumps(coverage,indent=2)+'\n')
    path.write_text(json.dumps(rows,indent=2))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertions enabled')
    run(Path(sys.argv[1]),Path(sys.argv[2]))
