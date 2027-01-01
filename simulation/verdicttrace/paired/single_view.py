"""Build an offline, dependency-free replay from validated case projections."""

import csv
import json
from pathlib import Path

from .. import io
from ..sim.scenes import key
from . import decide, dependence, paired_data, residual, single_study, witness


def traces(seed):
    """Reconstruct the signed sample's paired points with the original simulator."""
    for split, smoothed, bias, groups in single_study.VIEWS:
        for i in range(2):
            sensor = residual.Recorder()
            for event, _ in paired_data.generate_drive(
                seed, split, i, observe_source=sensor, smooth=smoothed, shared_bias=bias
            ):
                for group in groups:
                    if group not in single_study.SAMPLE_GROUPS:
                        continue
                    readings = single_study.select(sensor.samples[event.event_id], group)
                    series = {}
                    for side in decide.LAYERS:
                        series[side] = [
                            [t - event.tick_ms + 6120, a, b]
                            for t, a, b in dependence.aligned(event, side, readings[side])
                        ]
                    yield key("single-case", group, event.event_id), series


def payload(root, anchors, records, analysis):
    study = root / "study"
    choices = {r["event_id"]: r for r in analysis["reviews"]}
    batch = {r["event_id"]: r for r in records}
    if len(batch) != len(records):
        raise ValueError("duplicate witnessed event")
    matched = {}
    for seed in single_study.SEEDS:
        ground = {r["event_id"]: r for r in io.read_rows(study / f"labels-{seed}.jsonl")}
        curves = dict(traces(seed))
        for row in io.read_rows(study / f"windows-{seed}.jsonl"):
            source = row["event_id"]
            eid = key("single-case", row["condition"], source)
            if eid not in batch:
                continue
            if (
                eid in matched
                or source != batch[eid]["source_event"]
                or row["evidence"] != batch[eid]["evidence"]
            ):
                raise ValueError("invalid case link")
            matched[eid] = {
                "condition": row["condition"],
                "seed": seed,
                "cause": ground[source]["cause"],
                "positive": ground[source]["suspicious"],
                "traces": curves[eid],
                "verdicts": row["verdicts"],
            }
    cases = []
    for seq, r in enumerate(records, 2):
        eid = r["event_id"]
        proof = [
            witness._read(root / name / "outbox" / f"{seq:06d}.receipt")
            for name in ("primary", "replica")
        ]
        case = {
            k: r[k] for k in ("event_id", "tick_ms", "assessment", "signals", "evidence", "fleet")
        }
        case.update(
            matched[eid],
            seq=seq,
            digest=proof[0]["item"]["digest"],
            signatures=[p["signature"] for p in proof],
            received=r["delivery"]["observed"],
            shadow=r["shadow"]["observed"],
            review=choices.get(eid),
        )
        cases.append(case)

    def read(name):
        with (study / name).open(newline="") as f:
            return list(csv.DictReader(f))

    return {
        "cases": cases,
        "stats": analysis["stats"],
        "model": analysis["model"],
        "anchors": anchors,
        "overall": read("overall.csv"),
        "rates": read("prevalence.csv"),
        "by_cause": read("by_cause.csv"),
        "intervals": json.loads((study / "intervals.json").read_text()),
    }


def render(data):
    template = Path(__file__).with_name("single.html.in").read_text(encoding="utf-8")
    for slot, filename in (("@@STYLE@@", "single.css"), ("@@SCRIPT@@", "single.js")):
        template = template.replace(
            slot, Path(__file__).with_name(filename).read_text(encoding="utf-8")
        )
    if template.count("@@PAYLOAD@@") != 1:
        raise ValueError("expected one payload slot")
    body = io.canonical(data).decode("ascii").replace("<", r"\u003c")
    return template.replace("@@PAYLOAD@@", body).encode("utf-8")
