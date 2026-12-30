"""Summarize planning points and build a local briefing from saved results."""
from pathlib import Path
import argparse
import json

ROOT = Path(__file__).resolve().parent


def load_progress():
    data = json.loads((ROOT/"docs/progress.json").read_bytes())
    rows = data["items"]
    if sum(r["limit"] for r in rows) != 100 or len({r["name"] for r in rows}) != len(rows):
        raise ValueError("invalid progress weights")
    for r in rows:
        if not 0 <= r["now"] <= r["limit"] or not 0 <= r["before"] <= r["limit"]:
            raise ValueError("point allocation exceeds its weight")
        if not r["evidence"] or not all((ROOT/p).is_file() for p in r["evidence"]):
            raise ValueError("missing evidence for "+r["name"])
    return dict(data, points=sum(r["now"] for r in rows), before=sum(r["before"] for r in rows))


def render():
    progress = load_progress()
    results = json.loads((ROOT/"observer_reference/summary.json").read_bytes())
    raw = json.dumps(dict(progress=progress,study=results), sort_keys=True,
                     separators=(",", ":")).replace("<","\\u003c")
    template = (ROOT/"docs/status.template").read_text(encoding="utf-8")
    if template.count("/*DATA*/") != 1:
        raise ValueError("missing report data slot")
    return template.replace("/*DATA*/",raw).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true", help="regenerate docs/status.html from the saved data")
    args = parser.parse_args()
    data = load_progress()
    print(data["scope"],"•",data["as_of"])
    print(f"Estimated engineering progress {data['points']}% • previous {data['before']}%")
    for item in data["items"]:
        print(f"{item['name']:<35}{item['now']:>2} / {item['limit']:2}    {item['now']/item['limit']:>5.0%}")
    print(data["visibility"])
    print("Manual planning estimate only. File checks do not award points or verify signatures.")
    file = ROOT/"docs/status.html"
    if args.rebuild:
        file.write_bytes(render())
    if file.read_bytes()!=render():
        raise ValueError("saved view is stale. Check the inputs and run --rebuild")
    print(file)


if __name__ == "__main__":
    main()
