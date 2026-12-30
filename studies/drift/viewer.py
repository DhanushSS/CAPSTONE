"""Build the standalone local comparison page from the exported result tables."""
from pathlib import Path
import argparse
import csv
import json

HERE = Path(__file__).resolve().parent


def render(folder):
    data = {}
    for section, file in (("main","benchmarks"),("offset","offset_summary"),("timing","timing")):
        with (folder/(file+".csv")).open(encoding="utf-8") as f:
            data[section] = list(csv.DictReader(f))
    if [len(d) for d in data.values()]!=[504,180,11]:
        raise ValueError("The result tables are incomplete")
    payload = json.dumps(data,separators=(",",":")).replace("<","\\u003c")
    return (HERE/"viewer.template").read_text(encoding="utf-8").replace("DATA_ROWS",payload)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination",type=Path)
    p.add_argument("--results",type=Path,default=HERE/"results")
    options = p.parse_args()
    with options.destination.open("x",encoding="utf-8") as out:
        out.write(render(options.results))
