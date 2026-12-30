"""Build the standalone offline results viewer from recorded JSON."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent

def render():
    obj={k:json.loads((HERE/"results"/(k+".json")).read_bytes()) for k in
         ("classification","witness","observers","replay")}
    blob=json.dumps(obj,allow_nan=False,separators=(",",":")).replace("<",r"\u003c")
    return (HERE/"viewer.template").read_text().replace("__DATA__",blob)

if __name__=="__main__":
    (HERE/"VerdictTrace_Transfer_Lab.html").write_text(render(),encoding="utf-8")
