"""Local GhostTrace witness. Private subprocess protocol over standard I/O only."""
from base64 import b64decode, b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, NoEncryption


def pack(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def send(data):
    sys.stdout.buffer.write(pack(data)+b"\n")
    sys.stdout.buffer.flush()


def open_store(root):
    os.umask(0o077)
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    keyfile,dbfile = root/"witness.key",root/"ledger.sqlite"
    if keyfile.is_symlink() or dbfile.is_symlink() or root.is_symlink():
        raise ValueError("refusing linked store")
    if not keyfile.exists():
        if dbfile.exists():
            raise ValueError("missing signing identity")
        raw = Ed25519PrivateKey.generate().private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())
        with keyfile.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
    if os.name=="posix" and keyfile.stat().st_mode & 0o077:
        raise ValueError("unsafe identity permissions")
    key = Ed25519PrivateKey.from_private_bytes(keyfile.read_bytes())
    db = sqlite3.connect(dbfile,timeout=5)
    db.execute("PRAGMA synchronous=FULL")
    db.execute("CREATE TABLE IF NOT EXISTS evidence(seq INTEGER PRIMARY KEY, receipt BLOB NOT NULL, copy BLOB)")
    return db,key


def handle(db,key,msg):
    op=msg["op"]
    seq=msg["seq"]
    if type(seq) is not int or not 1<=seq<=1000000:
        raise ValueError("sequence out of range")
    row=db.execute("SELECT receipt,copy FROM evidence WHERE seq=?",(seq,)).fetchone()
    if op=="read":
        if row is None:
            return dict(record=None)
        return dict(record=json.loads(row[0]),payload=b64encode(row[1]).decode() if row[1] is not None else None)
    if op!="append" or type(msg["retain"]) is not bool:
        raise ValueError("unsupported operation")
    body=b64decode(msg["payload"],validate=True)
    if len(body)>2**20:
        raise ValueError("payload too large")
    item=dict(schema="ghosttrace-store-1",seq=seq,previous=msg["previous"],
              digest=sha256(body).hexdigest(),retained=msg["retain"])
    if row:
        saved=json.loads(row[0])
        if saved["item"]!=item:
            raise ValueError("conflicting replay")
        return dict(record=saved)
    last=db.execute("SELECT seq,receipt FROM evidence ORDER BY seq DESC LIMIT 1").fetchone()
    parent=sha256(last[1]).hexdigest() if last else "0"*64
    if seq!=(last[0]+1 if last else 1) or parent!=item["previous"]:
        raise ValueError("discontinuous append")
    receipt=dict(item=item,signature=key.sign(pack(item)).hex())
    db.execute("INSERT INTO evidence VALUES (?,?,?)",(seq,pack(receipt),body if msg["retain"] else None))
    return dict(record=receipt)


def main():
    db,key=open_store(Path(sys.argv[1]))
    send(dict(public_key=key.public_key().public_bytes_raw().hex(),pid=os.getpid()))
    try:
        for line in sys.stdin.buffer:
            try:
                if len(line)>1500000:
                    raise ValueError("oversize request")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    result=handle(db,key,json.loads(line))
                send(result)
            except (KeyError,TypeError,ValueError,sqlite3.Error):
                send(dict(error="request rejected"))
    finally:
        db.close()


if __name__=="__main__":
    main()
