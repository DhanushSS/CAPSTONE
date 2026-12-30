"""Disposable outage, restart, replay and recovery tests with a real child process."""
from contextlib import closing
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import os
from time import perf_counter_ns

from ..io import canonical
from ..ghosttrace import digest, START
from .vault import Outbox, Witness, verify_package


def require(test,msg):
    if not test:
        raise ValueError(msg)


def experiment(samples=24):
    with TemporaryDirectory() as d:
        home=Path(d)
        db=home/"witness"
        records=[dict(sequence=i,observed_ms=1000+i,value=i*i) for i in range(1,samples+1)]
        with Witness(db) as first:
            key=first.key
            client=Outbox(home/"local",key)
            require(first.pid!=os.getpid(),"expected process isolation")
            for obj in records[:samples//2]:
                client.enqueue(obj,retain=obj["sequence"]%2==1)
            previous,prefix=client.push(first)
            # Commit once, then simulate loss of the reply before the sender persists it.
            n=samples//2+1
            client.enqueue(records[n-1],retain=n%2==1)
            ack=first.append(n,prefix["tip"],canonical(records[n-1]),n%2==1)
            first.proc.kill()
            first.proc.wait(timeout=5)
        for obj in records[n:]:
            client.enqueue(obj,retain=obj["sequence"]%2==1)
        try:
            client.push(first)
        except ConnectionError:
            offline=True
        else:
            raise ValueError("unexpected service during outage")
        client=Outbox(home/"local",key)
        with Witness(db,key) as recovered:
            receipts,anchor=client.push(recovered)
            require(receipts[n-1]==ack,"ambiguous retry duplicated")
            require(client.push(recovered)==(receipts,anchor),"non-idempotent reconciliation")
            require(verify_package(records,receipts,anchor),"record check")
            try:
                recovered.append(1,START,b"changed")
            except ValueError:
                pass
            else:
                raise ValueError("conflicting append accepted")
            start=perf_counter_ns()
            clean=client.audit(recovered,anchor)
            ms=(perf_counter_ns()-start)/1e6
            require(set(clean)=={"verified"},"false alarm on intact files")
            try:
                verify_package(records[:len(previous)],previous,anchor)
            except ValueError:
                pass
            else:
                raise ValueError("stale prefix accepted")
            # A changed primary must never be automatically overwritten.
            for i in range(1,samples+1):
                p=client.file(i,"data")
                p.write_bytes(p.read_bytes()+b" ")
            altered=client.audit(recovered,anchor,recover=True)
            require(set(altered)=={"primary_mismatch"},"missed primary change")
            for i in range(1,samples+1):
                client.file(i,"data").unlink()
            missing=client.audit(recovered,anchor)
            restored=client.audit(recovered,anchor,recover=True)
            require(missing.count("recoverable")==(samples+1)//2 and
                    missing.count("committed_only")==samples//2,"retention accounting mismatch")
            require(restored.count("restored")==(samples+1)//2,"recovery count mismatch")
            for i in range(1,samples+1,2):
                require(client.file(i,"data").read_bytes()==canonical(records[i-1]),"wrong bytes")
        with closing(sqlite3.connect(db/"ledger.sqlite")) as conn, conn:
            conn.execute("UPDATE evidence SET copy=? WHERE seq=1",(b"damaged",))
        with Witness(db,key) as third:
            require(client.audit(third,anchor)[0]=="copy_mismatch","corrupted copy accepted")
        with closing(sqlite3.connect(db/"ledger.sqlite")) as conn, conn:
            conn.execute("DELETE FROM evidence WHERE seq>?",(len(previous),))
        with Witness(db,key) as back:
            try:
                client.audit(back,anchor)
            except ValueError:
                rollback=True
            else:
                raise ValueError("rollback accepted")
        # Negative control. A fresh local chain alone cannot identify the newest prefix.
        expected=START
        for body in records[:len(previous)]:
            expected=digest(canonical([expected,body]))
        def local_chain(rows):
            tip=START
            for body in rows:
                tip=digest(canonical([tip,body]))
            return tip
        return dict(samples=samples,restarted_key_matched=True,receipt_replayed_once=True,
                    offline_detected=offline,queued_without_ack=samples-len(previous),
                    conflicting_append_refused=True,intact_false_alarms=clean.count("primary_mismatch"),
                    changes_detected=altered.count("primary_mismatch"),missing=dict(Counter(missing)),
                    recovered=restored.count("restored"),missing_false_alarms=missing.count("primary_mismatch"),
                    corrupt_replica_detected=True,rollback_detected_with_pin=rollback,
                    old_local_prefix_still_self_consistent=local_chain(records[:len(previous)])==expected,
                    lost_suffix=samples-len(previous)),round(ms,3)
