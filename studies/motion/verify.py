"""Verify the local package files or compare a new replay with the included results."""
from pathlib import Path
import argparse
import hashlib
import gzip

ROOT = Path(__file__).resolve().parent

def check_manifest():
    seen = set()
    for record in (ROOT/'MANIFEST.sha256').read_text(encoding='utf-8').splitlines():
        digest,path = record.split('  ',1)
        p = ROOT/path
        if path in seen or not p.resolve().is_relative_to(ROOT) or not p.is_file():
            raise ValueError('Missing or unsafe entry '+path)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            raise ValueError('Content mismatch in '+path)
        seen.add(path)
    if len(seen)<1000:
        raise ValueError('Incomplete manifest')
    print(f'Checked {len(seen):,} package files.')

def compare(stored,other):
    base=ROOT/stored
    expected=sorted(p.relative_to(base) for p in base.rglob('*') if p.is_file())
    actual=sorted(p.relative_to(other) for p in other.rglob('*') if p.is_file())
    if expected!=actual:
        raise ValueError('The output file list differs in '+str(other))
    different_encodings=0
    for rel in expected:
        a=(base/rel).read_bytes()
        b=(other/rel).read_bytes()
        if a!=b:
            if rel.suffix=='.gz' and gzip.decompress(a)==gzip.decompress(b):
                different_encodings+=1
            else:
                raise ValueError('Replay mismatch in '+str(rel))
    print(f'{len(expected)} files in {other} matched. Gzip encoding differences: {different_encodings}.')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main',type=Path)
    ap.add_argument('--gaps',type=Path)
    opt=ap.parse_args()
    check_manifest()
    if opt.main:
        compare('results',opt.main)
    if opt.gaps:
        compare('gap_results',opt.gaps)
