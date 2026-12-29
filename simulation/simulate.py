"""Run VerdictTrace entirely in software or verify the included signed example."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import webbrowser
from verdicttrace import __version__
from verdicttrace.sim import study,followup,dashboard
from verdicttrace.io import canonical

HOME = Path(__file__).resolve().parent
EXAMPLE = HOME/"sim_reference"
# These constants are reproducibility anchors. The distribution itself must be trusted.
EXAMPLE_KEYS = (
    dict(pin="cfe0d17b677d405e65a08cb424833e9edc4e82826a8f9b7fb0c09f7f03b35076",
         public_key="ee988755dca4d1294c3572fa7c167f9eb962c0090e21be149ddbbb00dfaa2753"),
    dict(pin="1b763c48408b696379333829c0c67592ff32cfd28432a8269e31f3cbf68a75d4",
         public_key="6a0259f5d272ed6498643cec246a10a1b31fe9c0273d05ec8bb1f854ebad7c70"))


def check(folder,anchors):
    cfg,rows,stats = study.verify_and_grade(folder,**anchors[0])
    second = followup.verified_records(folder/"followup",cfg["seed"],cfg["groups"],**anchors[1])
    result = followup.report(study.flatten(second))
    for directory,s in ((folder,stats),(folder/"followup",result)):
        if (directory/"summary.json").read_bytes()!=canonical(s)+b"\n":
            raise ValueError("derived summary does not match the verified records")
    return cfg,rows,stats,second,result


def display(st,other):
    for title,n,ms in (("Original",st["n"],st["methods"]),("Follow-up",other["n"],other["overall"])):
        print(f"\n{title}  |  {n:,} simulated warning trials")
        print("Policy        Valid held     Misleading held    Fault held    Review markers")
        for m in (("radio","clock","track") if title=="Original" else followup.METHODS):
            def cell(l):
                return f"{ms[m][l]['blocked']}/{ms[m][l]['n']}"
            print(f"{m:14s}{cell('valid'):15s}{cell('misleading'):19s}{cell('fault'):14s}"
                  f"{sum(v.get('review',0) for v in ms[m].values()):,}")
    print("Held counts require receiver evidence. Unknown outcomes remain unresolved.")
    if st["fleet"]:
        v = st["fleet"]
        print(f"Signed witness decisions {v['decisive']}/{st['n']}. Wrong among decisive {v['wrong']}.")
    else:
        print("Witness votes disabled. Use --signed with the optional dependency to include them.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="VerdictTrace " + __version__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--verify-example",action="store_true",help="verify both signed reference runs and rebuild comparisons")
    mode.add_argument("--verify",type=Path,help="verify an existing run using separately retained receipt pins")
    mode.add_argument("--show",action="store_true",help="open the saved offline display without recalculating")
    p.add_argument("--pin",nargs=2,metavar=("PRIMARY","FOLLOWUP"),help="two receipt digests for --verify")
    p.add_argument("--keys",nargs=2,metavar=("PRIMARY","FOLLOWUP"),help="also verify both Ed25519 signatures")
    p.add_argument("--seed",type=int)
    p.add_argument("--groups",type=int,help="1 to 120 paired drive groups, default 60")
    p.add_argument("--out",type=Path,help="new run directory")
    p.add_argument("--open",action="store_true",help="open a newly generated dashboard")
    p.add_argument("--signed",action="store_true",help="include signed peers and receipt signatures")
    a = p.parse_args(argv)
    if (a.show or a.verify or a.verify_example) and (a.out or a.seed is not None or
            a.groups is not None or a.signed or a.open):
        p.error("Choose either a new run, --show, or verification.")
    if (a.keys or a.pin) and not a.verify:
        p.error("--keys and --pin are for --verify.")
    if a.verify and not a.pin:
        p.error("Retain and supply both receipt digests with --pin.")
    try:
        if a.show:
            page = EXAMPLE/"simulation.html"
            if not page.is_file():
                raise FileNotFoundError(page)
            print("Opening the saved example without live verification.",page)
            webbrowser.open(page.as_uri())
            return 0
        if a.verify or a.verify_example:
            out = a.verify or EXAMPLE
            anchors = EXAMPLE_KEYS if a.verify_example else tuple(
                dict(pin=a.pin[i],public_key=a.keys[i] if a.keys else None) for i in range(2))
            cfg,rows,stats,second,result = check(out,anchors)
            print("Both receipts, source records, policy replays and summaries verified.")
            print("Receipt signatures checked." if anchors[0]["public_key"] else "Pin-only verification.")
            display(stats,result)
            return 0
        seed = study.DEFAULT_SEED if a.seed is None else a.seed
        groups = study.DEFAULT_GROUPS if a.groups is None else a.groups
        out = a.out or HOME/"runs"/datetime.now().strftime("simulation-%Y%m%d-%H%M%S-%f")
        print("Running the paired simulation and checking its evidence.",flush=True)
        cfg,rows,stats,first = study.run(out,seed,groups,a.signed)
        print("Testing the review rule on a different seed.",flush=True)
        result,last = followup.run(out/"followup",seed,groups,a.signed)
        anchors = (first,last)
        second = followup.verified_records(out/"followup",seed,groups,**last)
        page = (out/"simulation.html").resolve()
        dashboard.render(page,cfg,rows,stats,anchors,second)
        display(stats,result)
        print("Keep these anchors outside the output folder.")
        print("--pin",*(x["pin"] for x in anchors))
        if a.signed:
            print("--keys",*(x["public_key"] for x in anchors))
        print("Dashboard",page)
        if a.open:
            webbrowser.open(page.as_uri())
        return 0
    except ImportError as e:
        print("Signed replay needs the optional package listed in requirements-signed.txt.",e,file=sys.stderr)
    except (OSError,ValueError,IndexError,KeyError,TypeError,AssertionError) as e:
        print("Simulation stopped. Evidence or input check failed.",e,file=sys.stderr)
    return 2


if __name__=="__main__":
    raise SystemExit(main())
