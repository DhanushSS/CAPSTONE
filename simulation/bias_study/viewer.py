"""Build the offline view from the saved aggregate tables and 288 read-only cases."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
DEST=HERE/"VerdictTrace_Evidence_Lab.html"
def build():
    src=(HERE.parent/"extension/viewer.template").read_text()
    styles=src.split("<style>")[1].split("</style>")[0]
    title=src.split("<title>")[0]+"<title>VerdictTrace · Late evidence</title>"
    values={k:json.loads((HERE/"results"/(k+".json")).read_bytes()) for k in ("summary","review","archive","external","retrospective")}
    return title+"<style>"+styles+"</style>\n"+(HERE/"lab.template").read_text().replace("__DATA__",json.dumps(values,allow_nan=False,separators=(",",":")).replace("<",r"\u003c"))
if __name__=="__main__":
    DEST.write_text(build(),encoding="utf8")
