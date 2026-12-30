"""Validate the delivery, optionally checking repeated results or fresh simulation runs."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from viewer import render

ROOT = Path(__file__).resolve().parent


def require(ok,message):
    if not ok:
        raise ValueError(message)


def package():
    seen = set()
    for row in (ROOT/"MANIFEST.sha256").read_text().splitlines():
        expected,name = row.split("  ",1)
        p = ROOT/name
        require(p.resolve().is_relative_to(ROOT) and p.is_file() and name not in seen,name)
        require(hashlib.sha256(p.read_bytes()).hexdigest()==expected,"Changed file "+name)
        seen.add(name)
    require(len(seen)>=40,"Incomplete study")
    require(render(ROOT/"results")== (ROOT/"VerdictTrace_Drift_Lab.html").read_text(encoding="utf-8"),
            "Viewer and tables differ")
    parent = ROOT.parent/"records"
    for name,item in json.loads((parent/"index.json").read_text()).items():
        if name[:3] in ("646","648","650"):
            require(hashlib.sha256((parent/name).read_bytes()).hexdigest()==item["sha256"],name)
    with (ROOT/"results/offset_drives.csv").open() as f:
        originals = [row for row in csv.DictReader(f) if row["case"]=="clean"]
    require(len(originals)==len({x["motion_sha"] for x in originals})==1000,"Drive count")
    print("Verified",len(seen),"files, the offline viewer and 1,000 distinct motion fingerprints")


def compare(folder):
    expected = ROOT/"results"
    names = {x.name for x in expected.iterdir() if x.is_file()}
    require(len(names)==17 and names=={x.name for x in folder.iterdir()},"Unexpected result files")
    encoding = 0
    for name in sorted(names):
        a = (expected/name).read_bytes()
        b = (folder/name).read_bytes()
        if a==b:
            continue
        require(name.endswith(".gz") and gzip.decompress(a)==gzip.decompress(b),name)
        encoding+=1
    print("Matched",len(names),"outputs with",encoding,"gzip encoding differences")


def generated(fresh,extra):
    count = 0
    for archive in sorted(ROOT.glob("??????-??????.zip")):
        with ZipFile(archive) as z:
            for name in z.namelist():
                seed = int(name[:6])
                folder = {654:(fresh/"sumo_new"),656:(fresh/"stops_new"),
                          658:(extra/"sumo_offset"),660:(extra/"stops_offset")}[seed//1000]
                require(name==f"{seed}.json.gz","Invalid archive path")
                require(gzip.decompress(z.read(name))==gzip.decompress((folder/name).read_bytes()),name)
                count+=1
    require(count==500,"Fresh drive count")
    print("Matched all 500 generated records")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare",type=Path)
    parser.add_argument("--inputs",type=Path,nargs=2,metavar=("FRESH","EXTRA"))
    options = parser.parse_args()
    package()
    if options.compare:
        compare(options.compare)
    if options.inputs:
        generated(*options.inputs)
