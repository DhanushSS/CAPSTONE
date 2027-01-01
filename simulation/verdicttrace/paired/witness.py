"""One evidence batch per outbox and witness ledger. No network by default."""

import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from ..ghosttrace import digest
from ..io import canonical
from ..lab import vault

# One pre-provisioned, dedicated remote ledger. No user value enters this command.
_REMOTE = (
    'exec "$HOME/CAPSTONE/.venv/bin/python" -I '
    '"$HOME/CAPSTONE/simulation/verdicttrace/lab/vault_worker.py" '
    '"$HOME/.verdicttrace/paired"'
)


def _key(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("expected a pinned 32-byte lowercase hex value")
    return value


def _alias(host):
    if not isinstance(host, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", host):
        raise ValueError("use a configured SSH host alias")
    return host


class _SSH(vault.Witness):
    """Alternative transport for the existing Witness protocol."""

    def __init__(self, host, pin):
        _key(pin)
        args = [
            "ssh",
            "-T",
            "-oBatchMode=yes",
            "-oStrictHostKeyChecking=yes",
            "-oConnectTimeout=10",
            "-oServerAliveInterval=10",
            "-oServerAliveCountMax=2",
            "-oLogLevel=ERROR",
            "-oForwardAgent=no",
            "-oClearAllForwardings=yes",
            "-oControlPath=none",
            _alias(host),
            _REMOTE,
        ]
        self.proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        try:
            hello = self.receive()
            if hello.get("public_key") != pin:
                raise ValueError("unrecognized witness key")
            self.key = pin
            self.pid = hello["pid"]
        except BaseException:
            self.close()
            raise


def ticket(records, pin):
    """Retain this separately while offline. Bind an ordered queue to its expected signer."""
    _key(pin)
    if type(records) is not list or not 1 <= len(records) <= 999_999:
        raise ValueError("expected a nonempty list of records")
    for record in records:
        if type(record) is not dict or len(canonical(record)) > 2**20:
            raise ValueError("invalid record or record too large")
    return {"key": pin, "count": len(records), "batch": digest(canonical(records))}


def queue(folder: Path, records: list[dict], pin: str) -> dict:
    """Write a fresh durable batch. Do not contact a witness or mark it verified."""
    expected = ticket(records, pin)
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    box = vault.Outbox(folder / "outbox", pin)
    for record in records:
        box.enqueue(record)
    return expected


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or linked evidence file {path.name}")
    raw = path.read_bytes()
    obj = json.loads(raw)
    if type(obj) is not dict or canonical(obj) != raw:
        raise ValueError(f"noncanonical evidence file {path.name}")
    return obj


def _records(folder, count, *, complete):
    base = Path(folder) / "outbox"
    if Path(folder).is_symlink() or base.is_symlink() or not base.is_dir():
        raise ValueError("missing or linked outbox")
    if type(count) is not int or not 1 <= count <= 999_999:
        raise ValueError("invalid record count")
    names = {p.name for p in base.iterdir() if p.suffix in (".data", ".entry", ".receipt")}
    if not 2 * count <= len(names) <= 3 * count:
        raise ValueError("incomplete or unexpected evidence")
    records, receipts = [], []
    for n in range(1, count + 1):
        prefix = f"{n:06d}."
        data = _read(base / (prefix + "data"))
        entry = _read(base / (prefix + "entry"))
        if canonical(entry) != canonical({"retain": True, "digest": digest(canonical(data))}):
            raise ValueError("outbox differs from record")
        receipt = prefix + "receipt"
        if complete or receipt in names:
            receipts.append(_read(base / receipt))
        records.append(data)
        names.difference_update((prefix + "data", prefix + "entry", receipt))
    if names:
        raise ValueError("unrecognized record sequence")
    return records, receipts


def open_verified(folder: Path, anchor: dict) -> list[dict]:
    """Verify offline against a caller-trusted anchor before exposing a single row."""
    if type(anchor) is not dict or set(anchor) != {"count", "key", "tip"}:
        raise ValueError("supply a separately retained anchor")
    _key(anchor["key"])
    _key(anchor["tip"])
    records, receipts = _records(folder, anchor["count"], complete=True)
    try:
        vault.verify_package(records, receipts, anchor)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("malformed witness evidence") from exc
    return records


def _push(folder, expected, worker, transport):
    records, _ = _records(folder, expected["count"], complete=False)
    if expected != ticket(records, expected["key"]):
        raise ValueError("queue differs from trusted ticket")
    box = vault.Outbox(Path(folder) / "outbox", expected["key"])
    _, anchor = box.push(worker)
    if ticket(open_verified(folder, anchor), anchor["key"]) != expected:
        raise ValueError("witnessed batch differs from trusted ticket")
    # Convenience only. An independent copy of the returned anchor is required.
    vault.atomic(Path(folder) / "anchor.json", canonical(anchor))
    return {"anchor": anchor, "transport": transport}


def relay(folder: Path, expected: dict, *, host: str) -> dict:
    """Retry a queued batch with the same out-of-band ticket and SSH alias."""
    with _SSH(host, expected["key"]) as worker:
        return _push(folder, expected, worker, "ssh")


def seal(folder: Path, records: list[dict], *, host=None, pin=None) -> dict:
    """Seal one new batch locally or through an explicitly pinned SSH witness."""
    if host is not None:
        _alias(host)
        expected = queue(folder, records, pin)
        return relay(folder, expected, host=host)
    if pin is not None:
        raise ValueError("a remote signing pin requires an SSH alias")
    with (
        TemporaryDirectory(prefix="paired-signer-") as tmp,
        vault.Witness(Path(tmp) / "private") as worker,
    ):
        expected = queue(folder, records, worker.key)
        return _push(folder, expected, worker, "local-process")
