"""Render a stand-alone explorer from aggregate tables only."""
import csv,json,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent


def build(path):
    data={}
    for k in ['rates','paired','reset','rate_sensitivity','transfer']:
        file=ROOT/('public_motion' if k=='transfer' else 'results')/(k+'.csv')
        with file.open() as f:data[k]=list(csv.DictReader(f))
    text=(ROOT/'viewer.template').read_text(encoding='utf-8')
    payload=json.dumps(data,separators=(',',':')).replace('<','\\u003c')
    with path.open('x',encoding='utf-8',newline='') as f:
        f.write(text.replace('@@DATA@@',payload))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    build(p.parse_args().output)
