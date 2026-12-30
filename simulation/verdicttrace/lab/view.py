"""Offline, self-contained lab. The CLI checks its bytes on every full replay."""
from pathlib import Path
from ..io import canonical


def render(records, reports, summary, anchor):
    incidents = []
    for i, (row, note) in enumerate(zip(records[1:-1], reports, strict=True),1):
        if row["event"]!=note["event"]:
            raise ValueError("report citation from another event")
        item = {k:row[k] for k in ("event","second","axis","session","split","outcome","gate",
                                   "trace","origins","model","counts","views")}
        item.update(index=i, note=note, truth=records[-1]["answers"][row["event"]])
        incidents.append(item)
    from .study import pair_results, require, digest
    pairs = pair_results()
    require(pairs["model"]==digest(canonical(records[0]["models"]["five_seconds"])),
            "motion supplement uses a different model")
    data = dict(rows=incidents,summary=summary,anchor=anchor,pairs=pairs)
    raw = canonical(data).replace(b"<",b"\\u003c").replace(b"&",b"\\u0026")
    page = Path(__file__).with_name("lab.template").read_bytes()
    if page.count(b"@@LAB@@")!=1:
        raise ValueError("bad HTML template")
    return page.replace(b"@@LAB@@",raw)
