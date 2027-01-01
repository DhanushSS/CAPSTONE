"""Two signed copies of one local sample, with read-only case review."""

from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from .. import io
from ..lab import vault
from . import investigate, second_witness, witness
from . import local_review as lr


def pathsums(folder):
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("expected an unlinked study directory")
    names = {}
    for item in sorted(folder.iterdir()):
        if item.is_symlink() or not item.is_file():
            raise ValueError("expected regular study files")
        names[item.name] = lr._digest(item)
    return names


def seal(root):
    study = root / "study"
    batch = [
        {"schema": "single-v1", "files": pathsums(study)},
        *io.read_rows(study / "cases.jsonl"),
    ]
    first = witness.seal(root / "primary", batch)["anchor"]
    second = root / "replica"
    # Lose an acknowledgement after a real local commit, then restart the worker.
    with TemporaryDirectory() as d:
        store = Path(d) / "private"
        with second_witness._FirstSession(store) as signer:
            expected = witness.queue(second, batch, signer.key)
            signer.stop = 2
            try:
                witness._push(second, expected, signer, "local-process")
            except second_witness._Interrupted:
                pass
            else:
                raise RuntimeError("no interruption")
        with vault.Witness(store, expected["key"]) as signer:
            if signer.request("read", 2)["record"] is None:
                raise ValueError("durable record lost")
            replica = witness._push(second, expected, signer, "local-process")["anchor"]
    anchors = {"primary": first, "replica": replica}
    io.write_json(root / "witnesses.json", anchors)
    return anchors


def checked(root, anchors):
    if (
        set(anchors) != {"primary", "replica"}
        or anchors["primary"]["key"] == anchors["replica"]["key"]
    ):
        raise ValueError("need distinct signer keys")
    batches = []
    for name in ("primary", "replica"):
        folder = root / name
        if witness._read(folder / "anchor.json") != anchors[name]:
            raise ValueError("unexpected signer anchor")
        batches.append(witness.open_verified(folder, anchors[name]))
    if io.canonical(batches[0]) != io.canonical(batches[1]):
        raise ValueError("witness mismatch")
    manifest, *records = batches[0]
    study = root / "study"
    if manifest != {"schema": "single-v1", "files": pathsums(study)} or io.canonical(
        records
    ) != io.canonical(list(io.read_rows(study / "cases.jsonl"))):
        raise ValueError("source differs from signed records")
    return records


def cases(records):
    result = investigate.run(records, limit=len(records))
    investigate.verify(records, result)
    return result["cases"]


def make_review(records, ask=None):
    """Cache only identical categorical requests. Never send signatures, IDs, or labels."""
    cache = {}

    def request(q):
        key = io.canonical(q)
        if key not in cache:
            cache[key] = ask(q)
        return cache[key]

    rows = []
    for case in cases(records):
        _, facts, required = lr._context(case)
        if ask is None:
            rows.append({"event_id": case["event_id"], "route": required or "B"})
            continue
        original = request({"kind": "route", "facts": facts, "choices": list(lr.TOPICS)})

        def advisor(q):
            return request(dict(q, kind="issues")) if q["kind"] == "route" else request(q)

        proposal = lr.route(case, advisor)
        rows.append(
            {
                "event_id": case["event_id"],
                "original": original,
                "proposed": proposal["proposed"],
                "question": proposal["question"],
            }
        )
    return {
        "model": lr.LOCK["model"] if ask else None,
        "revision": lr.LOCK["revision"] if ask else None,
        "choices": rows,
    }


def audit(records, saved):
    """Re-derive all summaries, checks, routes and cited fields, including guard overrides."""
    ml = saved.get("model") is not None
    if not ml and io.canonical(saved) != io.canonical(make_review(records)):
        raise ValueError("invalid rules-only review")
    if ml and (
        set(saved) != {"model", "revision", "choices"}
        or saved["model"] != lr.LOCK["model"]
        or saved["revision"] != lr.LOCK["revision"]
    ):
        raise ValueError("invalid review provenance")
    decisions = []
    stats = Counter()
    patterns = {}
    for case, choice in zip(cases(records), saved["choices"], strict=True):
        if case["event_id"] != choice["event_id"]:
            raise ValueError("unmatched case")
        _, facts, required = lr._context(case)
        if ml:
            if (
                set(choice) != {"event_id", "original", "proposed", "question"}
                or choice["original"] not in lr.TOPICS
            ):
                raise ValueError("unexpected model choice")
            suggestion = lr.route(
                case,
                lambda q, choice=choice: choice["proposed" if q["kind"] == "route" else "question"],
            )
            suggestion["original"] = choice["original"]
        else:
            suggestion = lr.route(
                case,
                lambda q, choice=choice: (
                    choice["route"] if q["kind"] == "route" else q["choices"][0]
                ),
            )
            suggestion["original"] = suggestion["proposed"] = None
        if required:
            stats["required"] += 1
            stats[required + "_required"] += 1
            if ml:
                # Same category pattern, same cached prompt decision. Weight each
                # pattern once as well as by its frequency in the queue.
                outcome = (required, suggestion["original"], suggestion["proposed"])
                if patterns.setdefault(io.canonical(facts), outcome) != outcome:
                    raise ValueError("inconsistent choices for one cached observation")
                for k in ("original", "proposed"):
                    stats[k] += int(suggestion[k] == required)
                    stats[required + "_" + k] += int(suggestion[k] == required)
                stats["overrides"] += int(suggestion["overridden"])
            if suggestion["route"] != required:
                raise ValueError("required evidence skipped")
        stats["verified_fields"] += len(suggestion["evidence"])
        stats["cases"] += 1
        decisions.append(suggestion)
    if ml:
        stats["patterns"] = len(patterns)
        stats["patterns_original"] = sum(a == b for a, b, _ in patterns.values())
        stats["patterns_proposed"] = sum(a == c for a, _, c in patterns.values())
    return {"model": saved["model"], "stats": dict(stats), "reviews": decisions}


def run(root, model=None, python=None):
    anchors = seal(root)
    verified = checked(root, anchors)
    print("Matching local records", len(verified) + 1, flush=True)
    with nullcontext(None) if model is None else lr.worker(model, python) as ask:
        report = make_review(verified, ask)
    results = audit(checked(root, anchors), report)
    io.write_json(root / "review.json", report)
    io.write_json(root / "routing.json", results["stats"])
    print(results["stats"], flush=True)
