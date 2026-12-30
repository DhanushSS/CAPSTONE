"""Optional offline evaluation of frozen V2X models on additional VeReMi partitions."""
from pathlib import Path
import argparse
import json
from verdicttrace.bench.data import cam_files, STOP, VEREMI, URBAN, URBAN_STOP
from verdicttrace.bench.evaluate import load_split, score_radio
from verdicttrace.io import write_json
from verdicttrace.ghosttrace import digest

MODEL = "e5c3a9b9748897cfe7fdaba389c3327b6b5e4e73db2043be2ab039e4bc18e87b"
ROOT = Path(__file__).resolve().parent


def run(folder):
    raw = (ROOT/"results/models.json").read_bytes()
    if digest(raw) != MODEL:
        raise ValueError("frozen model changed")
    fitted = json.loads(raw)
    existing = set()
    for source in (VEREMI, STOP, URBAN, URBAN_STOP):
        for part in (("Train","Validation","Test") if source in (VEREMI, STOP) else ("Test",)):
            for messages in cam_files(folder/source.filename, part, source):
                existing.update(key for _,_,key in messages)
    result = dict(model=MODEL, previous_keys=len(existing), partition="Validation", results={})
    first = None
    for name,source in (("urban_braking",URBAN),("urban_stop",URBAN_STOP)):
        target = load_split(folder/source.filename,"Validation",source)
        keys = set(target.keys)
        if existing & keys:
            raise ValueError("broadcast key already seen in training, calibration or prior test")
        if first is None:
            first = keys
        else:
            result["shared_keys"] = len(first & keys)
        result["results"][name] = dict(**target.describe(), previous_overlap=0,
                                        archive_sha256=source.sha256,
                                        scores=score_radio(target, fitted))
        del target
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,default=ROOT/"data/raw")
    parser.add_argument("--out",type=Path,required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("choose a new file")
    result = run(args.data)
    write_json(args.out,result)
    for name,s in result["results"].items():
        print(name,s["receptions"],s["scores"]["five_seconds"]["test"])
