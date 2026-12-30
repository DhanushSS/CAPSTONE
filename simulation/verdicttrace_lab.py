"""Run the local VerdictTrace simulation, replay evidence or ask a bounded question."""
import argparse
import json
from pathlib import Path
import subprocess

from verdicttrace.lab import study, investigator

# Preserve this tuple independently of the mutable evidence directory.
PIN = dict(key="27d643ea35dcdf263dc9d0d4fa0bd26596f99aa10e9b766fe07812247da80a1a",
           tip="59ad77692e708db313a80615d6349169f30c86c814e997dea896bfbe346f73b7",count=290)


def summary(s):
    n = s["investigator"]
    print(f'{sum(s["sessions"].values())} simulation drives  |  {n["events"]} evidence windows')
    for split, group in s["attribution"].items():
        q = group["five_seconds"]
        p = q["primary"]
        print(f"{split:<10}  {p['n']}/{q['n']} answered ({p['coverage']:.2%})"
              f"  |  {p['errors']} errors ({p['risk']:.2%} of answers)")
    print(f'{n["matched"]}/{n["citations"]} matching citations  |  {n["unresolved_preserved"]} unknown deliveries')
    print(f'{s["held_but_received"]} requested hold(s) still arrived. The model and votes are advisory.')


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--run", action="store_true", help="create a fresh signed run")
    group.add_argument("--verify-example",action="store_true",help="verify and regenerate the included study")
    group.add_argument("--verify",type=Path,metavar="FOLDER",help="fully replay a new run with --pin KEY TIP COUNT")
    group.add_argument("--ask", metavar="QUESTION",help="report, timeline, delivery, witnesses or why")
    parser.add_argument("--event",help="24-character identifier for --ask")
    parser.add_argument("--from-run",type=Path,metavar="FOLDER",help="use --ask on another run with --pin")
    parser.add_argument("--out",type=Path,help="new directory for --run")
    parser.add_argument("--pin",nargs=3,metavar=("KEY","TIP","COUNT"),help="independently recorded checkpoint")
    args = parser.parse_args()
    if args.run != (args.out is not None):
        parser.error("use --run and --out together")
    if (args.from_run or args.event) and not args.ask:
        parser.error("--event and --from-run require --ask")
    custom = args.verify or args.from_run
    if bool(custom)!=bool(args.pin):
        parser.error("custom runs require an independent --pin KEY TIP COUNT")
    folder = custom or study.REFERENCE
    try:
        pin = PIN if not custom else dict(key=args.pin[0],tip=args.pin[1],count=int(args.pin[2]))
        if args.run:
            anchor, data = study.build(args.out)
            summary(data)
            print("Save this checkpoint outside the evidence folder")
            print("--pin", anchor["key"], anchor["tip"], anchor["count"])
            print("Open",args.out/"lab.html")
        elif args.ask is not None:
            records, receipts = study.load(folder,pin)
            event = args.event or next(r["event"] for r in records[1:-1] if
                    r["gate"]["action"]=="QUARANTINE" and r["outcome"]=="received")
            n = next((i for i,r in enumerate(records) if r.get("event")==event),None)
            note, = investigator.inspect_verified(records,receipts,pin,args.ask,event)
            print("Verified evidence", event, f"records.json[{n}]")
            for c in note["claims"]:
                print(c["statement"], f'[{c["path"]} = {json.dumps(c["value"])}]')
            print("Open question •", note["open_question"])
        elif args.verify_example or args.verify:
            data = study.verify(folder,pin)
            summary(data)
            print("PASS • signatures, regenerated drives, model, controls, citations, table and offline page")
            print("Urban aggregate checked against pinned bytes. Raw data evaluation is separate.")
        else:
            print("Saved results • use --verify-example for full local replay")
            summary(study.read(folder/"summary.json"))
            print("Open",folder/"lab.html")
    except ImportError as e:
        parser.exit(2,f"Dependency unavailable ({e}). Install requirements-signed.txt in a virtual environment.\n")
    except (ValueError,KeyError,IndexError,TypeError,StopIteration,OSError,subprocess.SubprocessError) as e:
        parser.exit(1,f"Operation stopped • {e}\n")


if __name__=="__main__":
    cli()
