"""Local signed study of independent and shared observations on paired warnings."""
from datetime import datetime
from pathlib import Path
import argparse
import json
import sys

from verdicttrace import ghosttrace
from verdicttrace.sim import observer_cases as design, observer_study as study

HOME = Path(__file__).resolve().parent
REFERENCE = HOME / "observer_reference"
PIN = "fef36e41b218241d7baab2fe73ad93b5b5fbeb8f35a7d6a4f68ab39bb300fd2c"
KEY = "58f75b6ba5744573fe823bdd70e328354731dd8385ca20b6d4be04549f4e9d2a"


def display(summary):
    print(f"{summary['scenarios']:,} cases, {summary['comparisons']:,} condition comparisons, "
          f"{summary['envelopes']:,} signed claims")
    for seed in [*summary['seeds'], *([design.gen.SEEDS[0]] if summary['historical'] else [])]:
        print(f"\nSeed {seed}" + (" • historical pairs" if seed == design.gen.SEEDS[0] else ""))
        print("Condition          Pairs resolved    Wrong    No answer    Genuine / misleading stops")
        for m in design.MODES:
            group = summary['results'][str(seed)][m]
            r = group['sources']
            d = group['outcomes']['sources']
            print(f"{m:18} {r['resolved']:4}/{r['pairs']:<6} {r['wrong']:8}   "
                  f"{r['n']-r['answered']:8}       {d['genuine']['blocked']:3} / {d['misleading']['blocked']}")
    print("\nEach pair requires both labels correct. Stops are hypothetical. The original gate is unchanged.")
    print("Study checks", summary["checks"])


def example_pair(condition, event):
    records = ghosttrace.read_verified(REFERENCE, pin=PIN, public_key=KEY)
    for block in records[1:-1]:
        for trial in block["cases"]:
            if trial["event"] == event:
                pair = []
                for item in block["cases"]:
                    if item["pair"] != trial["pair"]:
                        continue
                    c = next(v for v in item["conditions"] if v["mode"] == condition)
                    pair.append(dict(event=item["event"], label=records[-1]["answers"][item["event"]],
                                     axis=item["axis"], input_digest=item["input_digest"],
                                     observed_rates={m:v["rate"] for m,v in c["readings"].items()},
                                     by_identity=c["verdicts"]["members"]["status"],
                                     by_source=c["verdicts"]["sources"]["status"],
                                     original=item["original"]["capture"],
                                     hypothetical=c["alternatives"]["sources"]["capture"]))
                if len(pair)!=2 or pair[0]["input_digest"]!=pair[1]["input_digest"]:
                    raise ValueError("invalid pair")
                return dict(condition=condition, seed=block["seed"], drive=block["group"]+1, pair=pair)
    raise ValueError("unknown example ID")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--verify-example",action="store_true",help="recompute every recorded vote and summary")
    mode.add_argument("--verify",type=Path,help="check a new run using its independent pin and key")
    mode.add_argument("--pair",metavar="SCENARIO",help="inspect both sides of one signed pair")
    mode.add_argument("--run",action="store_true",help="start a new simulation with fresh ephemeral keys")
    p.add_argument("--condition",choices=design.MODES,help="condition for --pair, default independent")
    p.add_argument("--seed",type=int,help="run a single new seed and omit the old replay")
    p.add_argument("--groups",type=int,help="1 to 120 groups, custom runs omit the old replay")
    p.add_argument("--out",type=Path,help="fresh destination for --run")
    p.add_argument("--pin")
    p.add_argument("--key")
    args = p.parse_args(argv)
    if args.condition and args.pair is None:
        p.error("--condition requires --pair")
    if not args.run and (args.groups is not None or args.seed is not None or args.out):
        p.error("use --run for a new experiment")
    if args.verify and not (args.pin and args.key):
        p.error("supply --pin and --key from the original run")
    if not args.verify and (args.pin or args.key):
        p.error("use --pin and --key only with --verify")
    try:
        if args.verify_example:
            summary = study.verify(REFERENCE, PIN, KEY, reference=True)
            print("Signed study, original inputs, claims, results and CSV verified.")
        elif args.verify:
            summary = study.verify(args.verify, args.pin, args.key)
            print("Verified custom signed study.")
        elif args.pair is not None:
            print(json.dumps(example_pair(args.condition or "independent", args.pair), indent=2))
            return 0
        elif args.run:
            out = args.out or HOME/"runs"/datetime.now().strftime("observers-%Y%m%d-%H%M%S-%f")
            seeds = design.SEEDS if args.seed is None else [args.seed]
            groups = 60 if args.groups is None else args.groups
            summary, anchor = study.run(out, seeds, groups, args.seed is None and args.groups is None)
            print("Run folder",out)
            print("Save both anchors separately.")
            print("--pin",anchor["pin"],"--key",anchor["public_key"])
        else:
            print("Saved results only. Use --verify-example for independent replay checks.")
            summary = json.loads((REFERENCE/"summary.json").read_bytes())
        display(summary)
        return 0
    except ImportError:
        print("Install the optional dependency in requirements-signed.txt for signed runs.",file=sys.stderr)
    except (OSError,ValueError,KeyError,IndexError,TypeError,AssertionError,StopIteration) as exc:
        print("Study halted.",exc,file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
