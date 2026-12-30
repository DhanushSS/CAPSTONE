"""Build the offline dashboard and flat per-condition tables from verified counts."""
from pathlib import Path
import csv,json

ROOT=Path(__file__).resolve().parent
folder=ROOT/'results'


def main():
    book={}
    rows=[['drive_set','condition','link','method','n','shared_left_after_journal','correct_speed',
           'wrong_speed','answered','all_errors','coverage_pct','unanswered']]
    for batch in ['standard','stop_start']:
        src=folder/batch
        data=json.loads((src/'summary.json').read_text())
        out=book[batch]=data
        out['extra']=json.loads((src/'followup.json').read_text())
        out['audit']=json.loads((src/'audit.json').read_text())
        assert out['audit']['total']==data['meta']['drives']*240
        for name,comp in data['comparisons'].items():
            key,link=name.split('/')
            for m,x in comp['methods'].items():
                assert x['answers']+x['withheld']==comp['n']
                rows.append([batch,key,link,m,comp['n'],comp['shared'],x['correct'],x['wrong'],
                             x['answers'],x['all_errors'],x['coverage'],x['withheld']])
    assert len(rows)==481
    with (ROOT/'benchmarks.csv').open('w',newline='') as f:
        csv.writer(f,lineterminator='\n').writerows(rows)
    book['timing']=list(csv.DictReader((folder/'timing'/'timing.csv').open()))
    book['changes']=json.loads((folder/'switching'/'switching.json').read_text())
    assert book['changes']['standard_step']['calibrated_wrong']==book['standard']['comparisons']['step/busy']['methods']['calibrated']['wrong']
    payload=json.dumps(book,separators=(',',':'))
    assert '</script' not in payload
    (ROOT/'VerdictTrace_Checkpoint_Lab.html').write_text(
       (ROOT/'dashboard.template').read_text().replace('__DB__',payload),encoding='utf8')


if __name__=='__main__':
    main()
