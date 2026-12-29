"""Detached receipts for canonical JSON records. A local witness models a second store.

The printed root or an independent public key must be kept outside the writable run.
A matching commitment says nothing about the physical truth of an observation.
"""
from hashlib import sha256
import json
from pathlib import Path
from collections import Counter
from .io import canonical, write_json

VERSION = "ghosttrace/1"
START = "0" * 64


def digest(data):
    return sha256(data).hexdigest()


def _sign(data, path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    key = Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    (path / "receipt.sig").write_bytes(key.sign(data))
    # A demo key is ephemeral. The private key is never written to disk.
    (path / "public.hex").write_text(pub.hex() + "\n", encoding="ascii")
    return pub.hex()


def seal(folder, records, *, signed=False, retain=True):
    payloads = folder / "records"
    witness = folder / "witness"
    payloads.mkdir()
    witness.mkdir()
    if retain:
        (witness / "copies").mkdir()
    receipts = []
    previous = START
    for i, record in enumerate(records, 1):
        payload = canonical(record) + b"\n"
        name = f"{i:04d}.json"
        (payloads / name).write_bytes(payload)
        if retain:
            (witness / "copies" / name).write_bytes(payload)
        unit = {"sequence": i, "previous": previous, "digest": digest(payload)}
        previous = digest(canonical(unit))
        receipts.append(unit)
    if not receipts:
        raise ValueError("empty batch")
    receipt = dict(schema=VERSION, count=len(receipts), tip=previous, entries=receipts)
    write_json(witness/"receipt.json", receipt)
    raw = (witness/"receipt.json").read_bytes()
    return {"pin": digest(raw), "public_key": _sign(raw, witness) if signed else None}


def _authenticate(raw, witness, pin, public_key):
    if pin is None and public_key is None:
        return "unanchored"
    if pin is not None and digest(raw) != pin:
        return "receipt_mismatch"
    if public_key is not None:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        try:
            sig = (witness/"receipt.sig").read_bytes()
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(sig, raw)
        except OSError:
            return "signature_unavailable"
        except (ValueError, InvalidSignature):
            return "signature_invalid"
    return "verified"


def _check_chain(raw):
    receipt = json.loads(raw)
    if not isinstance(receipt, dict) or receipt.get("schema") != VERSION:
        raise ValueError("bad schema")
    units = receipt["entries"]
    if not isinstance(units, list) or not units or receipt["count"] != len(units):
        raise ValueError("receipt length mismatch")
    tip = START
    for i, unit in enumerate(units, 1):
        if unit["sequence"] != i or unit["previous"] != tip:
            raise ValueError("broken chain")
        tip = digest(canonical(unit))
    if receipt["tip"] != tip:
        raise ValueError("wrong tip")
    return units


def verify(folder, *, pin=None, public_key=None):
    """Verify without modifying any evidence. Missing storage is not proof of alteration."""
    witness = folder/"witness"
    try:
        raw = (witness/"receipt.json").read_bytes()
    except OSError:
        return {"anchor": "receipt_unavailable", "ok": False}
    status = _authenticate(raw, witness, pin, public_key)
    if status != "verified":
        return {"anchor": status, "ok": False}
    try:
        entries = _check_chain(raw)
    except (KeyError, ValueError, TypeError, IndexError):
        return {"anchor": "invalid_chain", "ok": False}

    expected = set()
    results = []
    for i, entry in enumerate(entries, 1):
        name = f"{i:04d}.json"
        expected.add(name)
        try:
            body = (folder/"records"/name).read_bytes()
        except OSError:
            body = None
        try:
            copy = (witness/"copies"/name).read_bytes()
        except OSError:
            copy = None
        replica = ("absent" if copy is None else
                   "match" if digest(copy) == entry["digest"] else "mismatch")
        if body is not None:
            outcome = "verified" if digest(body) == entry["digest"] else "mismatch"
        elif replica == "match":
            outcome = "recoverable"
        else:
            outcome = "unavailable"
        results.append(dict(sequence=i, status=outcome, replica=replica))
    extras = sorted(p.name for p in (folder/"records").glob("*.json") if p.name not in expected)
    return {"anchor": status, "records": results, "extras": extras,
            "counts": dict(Counter(r["status"] for r in results)),
            "ok": not extras and all(r["status"] == "verified" and r["replica"] != "mismatch"
                                     for r in results)}


def read_verified(folder, *, pin=None, public_key=None):
    """Produce records from checked bytes, failing closed on an audit problem."""
    audit = verify(folder, pin=pin, public_key=public_key)
    if not audit["ok"]:
        raise ValueError("audit failed, report withheld")
    # Link the bytes consumed to the checked receipt even if files change mid-read.
    root = folder/"witness"
    raw = (root/"receipt.json").read_bytes()
    if _authenticate(raw, root, pin, public_key) != "verified":
        raise ValueError("receipt changed")
    records = []
    for i, entry in enumerate(_check_chain(raw), 1):
        buf = (folder/"records"/f"{i:04d}.json").read_bytes()
        if digest(buf) != entry["digest"]:
            raise ValueError("record changed")
        records.append(json.loads(buf))
    return records
