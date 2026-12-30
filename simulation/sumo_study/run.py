"""Command line entry point. All experiments are offline."""
from pathlib import Path
import argparse,json,sys
HERE=Path(__file__).resolve().parent
def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--audit',action='store_true',help='independent recount using Python standard library')
    g.add_argument('--rerun',type=Path,metavar='NEW_DIRECTORY',help='repeat the SUMO, traffic, and policy calculations')
    g.add_argument('--case',nargs=3,metavar=('SEED','SECOND','PROFILE'))
    p.add_argument('--jobs',type=int,default=4)
    args=p.parse_args()
    if not __debug__:raise RuntimeError('Python assertions must be enabled')
    if args.audit:
        from audit import audit
        audit(HERE/'results')
    elif args.rerun:
        import traffic,sumo_evaluate,count_results,stops,sensitivity
        if not 1<=args.jobs<=12:p.error('jobs must be 1 to 12')
        target=args.rerun.resolve()
        target.mkdir(parents=True,exist_ok=False)
        sumo_evaluate.verify()
        traffic.generate(target,args.jobs)
        sumo_evaluate.run(target,args.jobs)
        count_results.write(target)
        stops.run(target,args.jobs)
        expected=HERE/'results'
        paths={f.relative_to(expected) for f in expected.rglob('*') if f.is_file() and not f.name.startswith('.')}
        if len(paths)!=8 or paths!={f.relative_to(target) for f in target.rglob('*') if f.is_file()}:
            raise RuntimeError('unexpected file inventory')
        for q in sorted(paths):
            if (expected/q).read_bytes()!=(target/q).read_bytes():raise RuntimeError(f'Reproduction failed on {q}')
        assert sensitivity.compute(target)==json.loads((HERE/'mixture.json').read_bytes())
        print('All eight files and the sensitivity analysis reproduced.')
    elif args.case:
        import csv,gzip
        seed,sec,mode=args.case
        with gzip.open(HERE/'results/decisions.csv.gz','rt') as f:
            row=next((r for r in csv.DictReader(f) if r['seed']==seed and r['second']==sec and r['profile']==mode),None)
        if not row:p.error('expected a main seed 602000–602119 or 604000–604119, second 1–120 and clear or busy')
        with gzip.open(HERE/'results/telemetry.csv.gz','rt') as f:
            before=[r for r in csv.DictReader(f) if r['seed']==seed and 0<=int(sec)*10-int(r['tick'])<=2]
        print(json.dumps(dict(predictions=row,packet_journal=before),indent=2))
    else:
        print('Each row uses 14,400 checkpoints. Profiles repeat the same traffic. Extra evidence assumes a trusted sender log and independent speed.')
        for section in (HERE/'results',HERE/'results/stops'):
            for g,d in json.loads((section/'results.json').read_bytes())['groups'].items():
                m=d['methods']
                print(section.name,g,[(k,m[k]['answers'],m[k]['wrong']) for k in ('first','single','review','combined','wrong_actor')])
if __name__=='__main__':main()
