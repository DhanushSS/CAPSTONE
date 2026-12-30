"""Build and independently replay a signed, offline research run."""
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from ..ghosttrace import digest
from ..io import canonical, write_json
from ..sim import fleet, followup
from . import attribution, drives, incidents, investigator, origins, resilience
from .vault import Outbox, Witness, verify_package

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "simulation_reference"
EXTERNAL = "174e5b9b19964cbfef9e8b4f16339e6f2f7d9978dbfed3737029003fb9a315d7"
URBAN_PAIRS = "6f7c74580f56db0270dabbbac9bb45fe1d53645c966947dc0a0268fbf77cecce"
EXPECTED = 2 * incidents.SAMPLE_DRIVES * (drives.DURATION // incidents.SPACING)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    raw = path.read_bytes()
    obj = json.loads(raw)
    require(canonical(obj)+b"\n" == raw, f"unexpected encoding or changed data in {path.name}")
    return obj


def external():
    filename = ROOT/"results/urban_holdout.json"
    require(digest(filename.read_bytes()) == EXTERNAL, "urban measurements changed")
    data = read(filename)
    require(digest((ROOT/"results/models.json").read_bytes()) == data["model"], "benchmark model changed")
    return data


def pair_results():
    filename = ROOT/"results/urban_pairs.json"
    require(digest(filename.read_bytes()) == URBAN_PAIRS, "urban motion supplement changed")
    return read(filename)


def csv_data(predictions):
    stream = StringIO()
    columns = ("split","session","axis","second","truth","forced","runner_up","score","confidence",
               "bin_size","eligible","answer")
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for split, rows in predictions.items():
        writer.writerows(dict(split=split, **row) for row in rows)
    return stream.getvalue().encode("ascii")


def calculate(archived=None):
    start, cpu = perf_counter(), process_time()
    external()
    models, stats, predictions, infer_us = attribution.build()
    windows = csv_data(predictions)
    fault, audit_ms = resilience.experiment()
    signer = fleet.Observers() if archived is None else None
    book, epoch = ((signer.book, signer.epoch) if signer else
                   (archived[0]["cfg"]["book"], archived[0]["cfg"]["epoch"]))
    cfg = dict(cuts=followup.calibration(51), cut=origins.calibration(), book=book, epoch=epoch)
    fleet.validate_book(book)
    groups = origins.control_study(cfg["cut"])
    rows, answers = incidents.build(cfg, models["five_seconds"], signer=signer,
                                   stored=None if signer else archived[1:-1])
    require(len(rows)==EXPECTED, "unexpected event count")
    index = {(r["session"], r["second"]):r for batch in predictions.values() for r in batch}
    for row in rows:
        reference = index[row["session"],row["second"]]
        require(all(reference[k]==v for k,v in row["model"].items()) and
                reference["truth"]==answers[row["event"]]["pattern"], "wrong prediction for incident")
    if archived is None:
        try:
            import resource
            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            peak_mib = round(rss/(1024**2 if platform.system()=="Darwin" else 1024),2)
        except (ImportError, AttributeError):
            peak_mib = None
        profile = dict(system=platform.system(),machine=platform.machine(),python=platform.python_version(),
                       computation_wall_s=round(perf_counter()-start,3),parent_cpu_s=round(process_time()-cpu,3),
                       parent_peak_mib=peak_mib,model_p95_us=infer_us,clean_audit_ms=audit_ms)
    else:
        profile = archived[0]["profile"]  # Timings are signed host observations, never replay targets.
    header = dict(schema="lab-config-1",cfg=cfg,models=models,attribution=stats,recovery=fault,
                  similarity=groups,windows_digest=digest(windows),urban_digest=EXTERNAL,
                  sessions=drives.SESSIONS,duration_s=drives.DURATION,profile=profile)
    return [header,*rows,dict(schema="answer-key-1",answers=answers)], windows


def seal(records):
    with TemporaryDirectory() as d:
        store = Path(d)/"service"
        with Witness(store) as w:
            client = Outbox(Path(d)/"writer",w.key)
            for item in records:
                client.enqueue(item)
            receipts, anchor = client.push(w)
        with Witness(store,anchor["key"]) as restarted:
            require(set(client.audit(restarted,anchor))=={"verified"}, "failed post-restart audit")
    verify_package(records,receipts,anchor)
    return receipts, anchor


def derived(records,receipts,anchor,windows):
    reports = investigator.inspect_verified(records,receipts,anchor)
    rows, answers = records[1:-1], records[-1]["answers"]
    audit,_ = investigator.audit(rows,reports,answers)
    summary = {k:records[0][k] for k in ("sessions","duration_s","attribution","similarity","recovery","profile")}
    summary.update(investigator=audit,urban=external(),threshold=records[0]["cfg"]["cut"],
                   observer_signatures=sum(len(r["votes"]) for r in rows),
                   delivered=dict(Counter(r["outcome"] for r in rows)),
                   decisions=dict(Counter(r["gate"]["action"] for r in rows)),
                   held_but_received=sum(r["gate"]["action"]=="QUARANTINE" and
                                          r["outcome"] in ("received","late") for r in rows),
                   core_bytes=len(canonical(records))+len(canonical(receipts))+len(canonical(anchor))+3+len(windows))
    return reports, summary


def load(folder, anchor):
    require(anchor==read(folder/"anchor.json"), "the checkpoint does not match the supplied pin")
    records, receipts = read(folder/"records.json"), read(folder/"receipts.json")
    verify_package(records, receipts, anchor)
    require(len(records)==EXPECTED+2 and records[0]["schema"]=="lab-config-1" and
            records[-1]["schema"]=="answer-key-1" and
            all(r["schema"]=="incident-1" for r in records[1:-1]), "invalid experiment layout")
    return records, receipts


def build(folder):
    if folder.exists():
        raise FileExistsError("choose a new output folder")
    records, windows = calculate()
    receipts, anchor = seal(records)
    reports, summary = derived(records,receipts,anchor,windows)
    from .view import render
    page = render(records,reports,summary,anchor)
    folder.mkdir(parents=True,exist_ok=False)
    for name, value in (("records",records),("receipts",receipts),("anchor",anchor),
                        ("reports",reports),("summary",summary)):
        write_json(folder/(name+".json"), value)
    (folder/"windows.csv").write_bytes(windows)
    (folder/"lab.html").write_bytes(page)
    return anchor,summary


def verify(folder, anchor):
    records, receipts = load(folder,anchor)
    replay, windows = calculate(archived=records)
    require(canonical(records)==canonical(replay), "replayed models, evidence or labels differ")
    require((folder/"windows.csv").read_bytes()==windows, "changed prediction table")
    reports, summary = derived(records,receipts,anchor,windows)
    for name,value in (("reports",reports),("summary",summary)):
        require(canonical(read(folder/(name+".json")))==canonical(value), f"{name} differs from replay")
    from .view import render
    require((folder/"lab.html").read_bytes()==render(records,reports,summary,anchor), "offline lab differs")
    return summary
