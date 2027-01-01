"""Re-witness one verified paired batch. Only explicitly authorized relay can use SSH."""

import argparse
import json
import shlex
import subprocess
from pathlib import Path

from ..io import canonical
from ..lab import vault
from . import pipeline, witness


def _sibling(folder, suffix):
    return folder.with_name(folder.name + suffix)


def _separate(*paths):
    resolved = [p.resolve() for p in paths]
    if any(
        a.is_relative_to(b)
        for i, a in enumerate(resolved)
        for j, b in enumerate(resolved)
        if i != j
    ):
        raise ValueError("use disjoint source, queue, private ledger and detached files")


def _source(run, checkpoint):
    anchor = pipeline._json(checkpoint)
    pipeline.verify(run, checkpoint)
    if anchor != pipeline._json(checkpoint):
        raise ValueError("source checkpoint changed while verifying")
    return anchor, witness.open_verified(run / "evidence", anchor)


def _load(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("require a detached regular file for " + path.name)
    return pipeline._json(path)


def _save(path, obj):
    # The outbox and ledger each have one writer. Never replace a conflicting checkpoint.
    if path.exists() or path.is_symlink():
        if canonical(_load(path)) != canonical(obj):
            raise ValueError("conflicting detached file " + path.name)
    else:
        vault.atomic(path, canonical(obj) + b"\n")


def _paths(run, checkpoint, folder, store=None):
    ticket = _sibling(folder, ".ticket.json")
    anchor = _sibling(folder, ".checkpoint.json")
    if folder.is_symlink() or (store is not None and store.is_symlink()):
        raise ValueError("refusing linked queue or signer directory")
    _separate(run, checkpoint, folder, ticket, anchor, *([store] if store else []))
    return ticket, anchor


def _plan(source, records, key, transport):
    if source["key"] == key:
        raise ValueError("the second witness needs a distinct key")
    return {"source": source, "transport": transport, "expected": witness.ticket(records, key)}


def _queue(folder, ticket, anchor, plan, records):
    if any(p.exists() or p.is_symlink() for p in (ticket, anchor, folder)):
        raise FileExistsError("choose a fresh queue and detached file names")
    expected = plan["expected"]
    if witness.queue(folder, records, expected["key"]) != expected:
        raise ValueError("queue differs from original evidence")
    _save(ticket, plan)


def _pending(folder, ticket, plan):
    if canonical(_load(ticket)) != canonical(plan):
        raise ValueError("ticket differs from expected signer, transport or source")
    expected = plan["expected"]
    rows, _ = witness._records(folder, expected["count"], complete=False)
    if witness.ticket(rows, expected["key"]) != expected:
        raise ValueError("queued records differ from original evidence")


def _compare(folder, anchor, source, records):
    if source["key"] == anchor["key"]:
        raise ValueError("the two checkpoints use the same signer")
    second = witness.open_verified(folder, anchor)
    if canonical(second) != canonical(records):
        raise ValueError("different signed payloads or order")
    return {
        "status": "verified",
        "matching_records": len(second),
        "matching_events": len(second) - 1,
        "distinct_public_keys": True,
        "source_tip": source["tip"],
        "second_tip": anchor["tip"],
    }


def verify(run, folder, checkpoint, anchor):
    """Offline verification uses independently retained anchors and no signer."""
    _separate(run, folder, checkpoint, anchor)
    source, records = _source(run, checkpoint)
    return _compare(folder, _load(anchor), source, records)


def _finish(folder, anchor_path, result, source, records):
    _compare(folder, result["anchor"], source, records)
    _save(anchor_path, result["anchor"])
    report = _compare(folder, _load(anchor_path), source, records)
    return dict(report, transport=result["transport"], detached_anchor=str(anchor_path))


class _Interrupted(ConnectionError):
    """The local fixture intentionally loses one acknowledgement after a durable commit."""


class _FirstSession(vault.Witness):
    def append(self, seq, *args):
        receipt = super().append(seq, *args)
        if seq == self.stop:
            raise _Interrupted
        return receipt


def local(run, folder, checkpoint, store, *, resume=False, stop=2):
    """Start two local worker processes, simulating an interrupted first session."""
    ticket, anchor = _paths(run, checkpoint, folder, store)
    source, records = _source(run, checkpoint)
    mode = "local-rehearsal"
    if not resume:
        if not 1 <= stop < len(records):
            raise ValueError("interrupt after a valid non-final record")
        if any(p.exists() or p.is_symlink() for p in (store, folder, ticket, anchor)):
            raise FileExistsError("rehearsal requires a fresh private store and queue")
        store.mkdir(mode=0o700, parents=True, exist_ok=False)
        with _FirstSession(store) as signer:
            plan = _plan(source, records, signer.key, mode)
            _queue(folder, ticket, anchor, plan, records)
            signer.stop = stop
            try:
                witness._push(folder, plan["expected"], signer, mode)
            except _Interrupted:
                pass
            else:
                raise RuntimeError("expected an interrupted acknowledgement")
    if not all((store / name).is_file() for name in ("witness.key", "ledger.sqlite")):
        raise ValueError("missing local ledger or signer key")
    key = _load(ticket)["expected"]["key"]
    plan = _plan(source, records, key, mode)
    _pending(folder, ticket, plan)
    prior = len(list((folder / "outbox").glob("*.receipt")))
    with vault.Witness(store, key) as signer:
        if not resume and (prior != stop - 1 or signer.request("read", stop)["record"] is None):
            raise ValueError("interruption did not preserve the expected prefix")
        result = witness._push(folder, plan["expected"], signer, mode)
        if signer.request("read", len(records) + 1)["record"] is not None:
            raise ValueError("unexpected extra ledger records")
    report = _finish(folder, anchor, result, source, records)
    return dict(report, prior_receipts=prior, simulated_lost_ack=None if resume else stop)


def _configured(alias):
    """Conservative allowlist of literal, dedicated Host stanzas in the user config."""
    witness._alias(alias)
    selected = False
    for line in (Path.home() / ".ssh/config").read_text(encoding="utf-8").splitlines():
        parts = shlex.split(line, comments=True)
        if not parts:
            continue
        name = parts[0].lower()
        if name in ("host", "match"):
            selected = name == "host" and parts[1:] == [alias]
        elif selected and name == "hostname" and len(parts) == 2 and parts[1]:
            return
    raise ValueError("use an explicit Host alias and HostName in ~/.ssh/config")


def remote(run, folder, checkpoint, pin, *, alias=None, authorize=False):
    """Queue locally. A separate relay command is the only opt-in for remote transfer."""
    ticket, anchor = _paths(run, checkpoint, folder)
    source, records = _source(run, checkpoint)
    plan = _plan(source, records, pin, "ssh")
    if alias is None:
        _queue(folder, ticket, anchor, plan, records)
        return {"status": "pending", "records": len(records), "ticket": str(ticket)}
    if authorize is not True:
        raise ValueError("explicit remote-copy authorization required")
    _pending(folder, ticket, plan)
    _configured(alias)
    result = witness.relay(folder, plan["expected"], host=alias)
    return _finish(folder, anchor, result, source, records)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd in ("rehearse", "resume", "queue", "relay", "verify"):
        sub = commands.add_parser(cmd, allow_abbrev=False)
        sub.add_argument("run", type=Path)
        sub.add_argument("folder", type=Path)
        sub.add_argument("--checkpoint", type=Path, required=True)
        if cmd in ("rehearse", "resume"):
            sub.add_argument("--store", type=Path, required=True)
        if cmd == "rehearse":
            sub.add_argument(
                "--stop", type=int, default=2, help="lose this receipt on first delivery"
            )
        if cmd in ("queue", "relay"):
            sub.add_argument("--pin", required=True)
        if cmd == "relay":
            sub.add_argument("--ssh-alias", required=True)
            sub.add_argument("--authorize-remote-copy", action="store_true", required=True)
        if cmd == "verify":
            sub.add_argument("--anchor", type=Path, required=True)
    args = parser.parse_args()
    common = (args.run, args.folder, args.checkpoint)
    try:
        if args.command == "verify":
            result = verify(*common, args.anchor)
        elif args.command in ("rehearse", "resume"):
            result = local(
                *common, args.store, resume=args.command == "resume", stop=getattr(args, "stop", 2)
            )
        elif args.command == "queue":
            result = remote(*common, args.pin)
        else:
            result = remote(
                *common, args.pin, alias=args.ssh_alias, authorize=args.authorize_remote_copy
            )
        print(json.dumps(result, sort_keys=True))
    except (
        OSError,
        ValueError,
        AttributeError,
        RuntimeError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        parser.exit(1, f"Witness verification incomplete. {exc}\n")


if __name__ == "__main__":
    main()
