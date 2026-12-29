"""Reproduce or inspect the VerdictTrace independent benchmarks with Python 3.10+."""
import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import sys
from urllib.error import URLError
import webbrowser
from zipfile import BadZipFile

from verdicttrace import __version__
from verdicttrace.bench import VERSION, data, evaluate
from verdicttrace.io import write_json

HOME = Path(__file__).resolve().parent
FULL = (data.GEM, data.VEREMI, data.STOP, data.URBAN, data.URBAN_STOP)
NAMES = {"current_only": "Current message", "with_history": "Braking + history",
         "both_scenarios": "Mixed training", "five_seconds": "5 s context"}
CONDITIONS = {"highway":"Highway braking", "stop":"Highway sudden stop",
              "urban":"Urban braking", "urban_stop":"Urban sudden stop"}


def fresh(folder,fetch,quick):
    specs = FULL[:3] if quick else FULL
    paths = {}
    for spec in specs:
        print("Checking",spec.filename,flush=True)
        paths[spec] = data.acquire(folder,spec,fetch)
    print("Checking recorded CAN frames",flush=True)
    can = evaluate.can_benchmark(paths[data.GEM])
    print("Training on highway splits, selecting cutoffs on validation, then scoring test receptions.",
          flush=True)
    extra = [] if quick else [("urban",paths[data.URBAN],data.URBAN),
                              ("urban_stop",paths[data.URBAN_STOP],data.URBAN_STOP)]
    radio,model = evaluate.radio_benchmark(paths[data.VEREMI],paths[data.STOP],extra)
    return dict(version=VERSION, can=can, radio=radio, sources=[asdict(s) for s in specs]),model


def percent(n):
    if n is None:
        return "—"
    return "<0.01%" if 0<n<0.0001 else f"{n*100:.2f}%"


def show(result):
    c=result["can"]
    print(f"\nRecorded GEM-CAN | {c['normal']:,} normal-capture frames | {c['scenario']:,} scenario frames")
    for name,r in c["policies"].items():
        print(f"{name:<19} F1 {percent(r['scenario']['f1']):>8}   "
              f"normal tail FPR {percent(r['clean_test']['fpr']):>7}   "
              f"scenario FPR {percent(r['scenario']['fpr']):>7}")
        print("  "+"  ".join(f"{k} {g['flagged']}/{g['n']}" for k,g in r["by_category"].items()))
    v=result["radio"]
    print("\nSimulated VeReMi NextGen | each row counts receiver observations")
    for key,obj in [("highway",v),*sorted(v["transfer"].items())]:
        print("\n"+CONDITIONS[key],f"| {obj['test']['receptions']:,} test receptions")
        print("Model                  Recall         FPR          F1")
        for n,label in NAMES.items():
            m=obj["policies"][n]["test"]
            print(f"{label:<21}{percent(m['recall']):>8}{percent(m['fpr']):>12}{percent(m['f1']):>12}")
        g=obj["policies"]["five_seconds"]["bundles"]
        print(f"Review only | {g['items']:,} receptions grouped into {g['cases']:,} cases")
    print("\nThe two domains are separate. A review item is not a confirmed detection.")


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="VerdictTrace " + __version__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true",help="download missing pinned archives and run")
    mode.add_argument("--run",action="store_true",help="run only from existing local archives")
    parser.add_argument("--quick",action="store_true",help="omit both large urban test archives")
    parser.add_argument("--data",type=Path,default=HOME/"data/raw")
    parser.add_argument("--out",type=Path,help="new output directory")
    parser.add_argument("--open",action="store_true",help="open the saved or regenerated report")
    args=parser.parse_args(argv)
    if not args.fetch and not args.run and (args.quick or args.out):
        parser.error("Use --fetch or --run to regenerate output.")
    try:
        if not args.fetch and not args.run:
            out=HOME/"results"
            result=json.loads((out/"benchmark.json").read_bytes())
            print("Saved reference results | no model retraining or network access")
        else:
            from verdicttrace.bench.page import render
            out=args.out or HOME/"runs"/("benchmark-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
            if out.exists():
                raise FileExistsError("Choose a new result folder. Existing output is preserved.")
            result,model=fresh(args.data,args.fetch,args.quick)
            out.mkdir(parents=True, exist_ok=False)
            write_json(out/"benchmark.json", result)
            write_json(out/"models.json",model)
            render(result,out/"benchmark.html")
            reference=json.loads((HOME/"results/benchmark.json").read_bytes())
            if args.quick:
                reference["sources"]=reference["sources"][:3]
                for k in ("urban","urban_stop"):
                    reference["radio"]["transfer"].pop(k)
            if result==reference:
                print("All metrics reproduce the corresponding reference run.")
            else:
                print("Recomputed metrics differ from the reference. Inspect benchmark.json.",file=sys.stderr)
        show(result)
        page=(out/"benchmark.html").resolve()
        print("Report",page)
        if args.open:
            webbrowser.open(page.as_uri())
        return 0
    except (ValueError, OSError, URLError, BadZipFile) as err:
        print(f"Benchmark stopped | {err}", file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
