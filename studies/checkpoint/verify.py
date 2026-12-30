"""Check package bytes, then optionally compare an independent replay directory."""
from pathlib import Path
import argparse
import gzip
import hashlib

ROOT=Path(__file__).resolve().parent


def check():
    seen=set()
    for row in (ROOT/'MANIFEST.sha256').read_text().splitlines():
        h,name=row.split('  ',1)
        path=ROOT/name
        if not path.resolve().is_relative_to(ROOT) or name in seen or not path.is_file():
            raise ValueError('Missing or unsafe path '+name)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=h:
            raise ValueError('Changed file '+name)
        seen.add(name)
    if len(seen)<600:
        raise ValueError('Incomplete manifest')
    print('Package files verified',len(seen))


def compare(new):
    original=ROOT/'results'
    def files(p):
        return sorted(f.relative_to(p) for f in p.rglob('*') if f.is_file())
    names=files(original)
    if names!=files(new) or len(names)!=18:
        raise ValueError('Expected all 18 output files')
    count=0
    for rel in names:
        a,b=(original/rel).read_bytes(),(new/rel).read_bytes()
        if a==b:
            continue
        if rel.suffix=='.gz' and gzip.decompress(a)==gzip.decompress(b):
            count+=1
        else:
            raise ValueError('Results differ in '+str(rel))
    print('Matching results',len(names),'including gzip representation differences',count)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compare',type=Path)
    opt=p.parse_args()
    check()
    if opt.compare:
        compare(opt.compare)
