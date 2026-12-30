"""Client, durable outbox and offline receipt verification for a single writer."""
from base64 import b64encode, b64decode
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from ..ghosttrace import digest, START
from ..io import canonical


def check_receipt(record, key, seq, previous):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    item=record["item"]
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
            bytes.fromhex(record["signature"]),canonical(item))
    except (InvalidSignature,TypeError,ValueError) as err:
        raise ValueError("receipt signature failed") from err
    if (item["schema"]!="ghosttrace-store-1" or item["seq"]!=seq or item["previous"]!=previous
            or type(item["retained"]) is not bool):
        raise ValueError("receipt sequence failed")
    return digest(canonical(record))


def verify_package(records, receipts, anchor):
    """Verify exact canonical payloads and signed ordering before analysis."""
    if len(records)!=anchor["count"] or not records:
        raise ValueError("missing records or stale checkpoint")
    prev=START
    for seq,(record,receipt) in enumerate(zip(records,receipts,strict=True),1):
        prev=check_receipt(receipt,anchor["key"],seq,prev)
        if receipt["item"]["digest"]!=digest(canonical(record)):
            raise ValueError("content differs from commitment")
    if anchor["tip"]!=prev:
        raise ValueError("chain tip differs from checkpoint")
    return True


def atomic(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


class Witness:
    def __init__(self,root,expected=None):
        self.proc=subprocess.Popen([sys.executable,"-I",str(Path(__file__).with_name("vault_worker.py")),
                                    str(Path(root).absolute())], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            hello=self.receive()
            self.key=hello["public_key"]
            self.pid=hello["pid"]
            if expected is not None and self.key!=expected:
                raise ValueError("unrecognized witness key")
        except BaseException:
            self.close()
            raise

    def receive(self):
        raw=self.proc.stdout.readline()
        if not raw:
            raise ConnectionError("witness offline or could not open its protected store")
        data=json.loads(raw)
        if "error" in data:
            raise ValueError(data["error"])
        return data

    def request(self,op,seq,**values):
        if self.proc.poll() is not None:
            raise ConnectionError("witness unavailable")
        self.proc.stdin.write(canonical(dict(op=op,seq=seq,**values))+b"\n")
        self.proc.stdin.flush()
        return self.receive()

    def append(self,seq,prev,body,retain=True):
        if len(body)>2**20:
            raise ValueError("payload too large")
        rec=self.request("append",seq,previous=prev,payload=b64encode(body).decode(),
                         retain=retain)["record"]
        check_receipt(rec,self.key,seq,prev)
        if rec["item"]["digest"]!=digest(body) or rec["item"]["retained"]!=retain:
            raise ValueError("witness acknowledged different contents")
        return rec

    def close(self):
        if self.proc.stdin.closed:
            return
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()
        self.proc.stderr.close()

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.close()


class Outbox:
    """One local writer. Keep the returned checkpoint outside both stores."""
    def __init__(self,root,public_key):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
        self.key=public_key

    def file(self,n,ext):
        return self.root/f"{n:06d}.{ext}"

    def enqueue(self,obj,retain=True):
        if type(retain) is not bool:
            raise ValueError("invalid retention")
        n=max([int(p.stem) for p in self.root.glob("*.entry")],default=0)+1
        payload=canonical(obj)
        atomic(self.file(n,"data"),payload)
        atomic(self.file(n,"entry"),canonical(dict(digest=digest(payload),retain=retain)))
        return n

    def push(self,worker):
        if worker.key!=self.key:
            raise ValueError("key changed")
        tip=START
        receipts=[]
        for seq,path in enumerate(sorted(self.root.glob("*.entry")),1):
            if path!=self.file(seq,"entry"):
                raise ValueError("outbox gap")
            entry=json.loads(path.read_bytes())
            stored=self.file(seq,"receipt")
            if stored.is_file():
                rec=json.loads(stored.read_bytes())
                # Fail closed if the service lost an acknowledged prefix.
                if worker.request("read",seq)["record"]!=rec:
                    raise ValueError("remote checkpoint missing or different")
            else:
                body=self.file(seq,"data").read_bytes()
                if digest(body)!=entry["digest"]:
                    raise ValueError("pending record changed")
                rec=worker.append(seq,tip,body,entry["retain"])
                atomic(stored,canonical(rec))
            tip=check_receipt(rec,self.key,seq,tip)
            if rec["item"]["digest"]!=entry["digest"] or rec["item"]["retained"]!=entry["retain"]:
                raise ValueError("unexpected receipt")
            receipts.append(rec)
        return receipts,dict(tip=tip,count=len(receipts),key=self.key)

    def audit(self,worker,anchor,recover=False):
        if worker.key!=anchor["key"] or self.key!=worker.key:
            raise ValueError("identity mismatch")
        tip,checked=START,[]
        for i in range(1,anchor["count"]+1):
            reply=worker.request("read",i)
            record=reply["record"]
            if record is None:
                raise ValueError("incomplete remote checkpoint")
            tip=check_receipt(record,self.key,i,tip)
            checked.append(reply)
        if tip!=anchor["tip"]:
            raise ValueError("checkpoint mismatch")
        states=[]
        for i,r in enumerate(checked,1):
            path=self.file(i,"data")
            want=r["record"]["item"]["digest"]
            copy=b64decode(r["payload"],validate=True) if r["payload"] is not None else None
            if copy is not None and digest(copy)!=want:
                states.append("copy_mismatch")
            elif path.is_file():
                states.append("verified" if digest(path.read_bytes())==want else "primary_mismatch")
            elif copy is None:
                states.append("committed_only")
            elif not recover:
                states.append("recoverable")
            else:
                # Never overwrite a changed primary, including a newly appeared file.
                with path.open("xb") as f:
                    f.write(copy)
                    f.flush()
                    os.fsync(f.fileno())
                states.append("restored" if digest(path.read_bytes())==want else "restore_failed")
        return states
