"""Audit long drives, abstention, source controls, durable receipts and analyst reporting."""
from dataclasses import replace
from copy import deepcopy
import csv
from importlib.util import find_spec
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verdicttrace.lab import attribution, drives, incidents, origins, resilience, study, inspector, investigator, view
from verdicttrace.lab.vault import Outbox, Witness, verify_package
from verdicttrace.io import canonical
from verdicttrace.ghosttrace import digest
from verdicttrace_lab import PIN

SIGNED = find_spec("cryptography") is not None
BASE = study.REFERENCE


class LongDrives(unittest.TestCase):
    def test_split_namespaces(self):
        keys = {drives.key("long-drive-1",part,i) for part,n in drives.SESSIONS.items() for i in range(n)}
        self.assertEqual(len(keys),200)
        with self.assertRaises(ValueError):
            drives.generate("holdout",40)

    def test_generators_are_different_and_replayable(self):
        d = drives.generate("holdout",1)
        self.assertEqual(d,drives.generate("holdout",1))
        self.assertNotEqual(d.states,drives.generate("transfer",1).states)
        self.assertEqual(len(d.truth),120)
        self.assertEqual(set(d.truth),set(drives.CAUSES))

    def test_late_current_and_gaps_do_not_leak(self):
        xs = [drives.Reading(t,t*100+40,t,0) for t in (1,5,6,7,10,11,12)]
        self.assertEqual(drives.present(xs,11),tuple(xs[4:6]))
        self.assertEqual(drives.present([replace(xs[-1],seen_ms=1241)],12),())
        self.assertEqual(drives.present(xs+[replace(xs[-1],state=100.)],12),())

    def test_future_readings_do_not_change_past(self):
        d = drives.generate("train",0)
        a = next(drives.windows(d))
        other = replace(d,radio=tuple(x for x in d.radio if x.tick<=10))
        self.assertEqual(a,next(drives.windows(other)))

    def test_feature_and_gate_input_isolate_hidden_truth(self):
        d = drives.generate("transfer",6)
        fake = replace(d,truth=("outage",)*120,states=(987.,)*len(d.states))
        a,b = list(drives.windows(d)),list(drives.windows(fake))
        self.assertEqual([x["x"] for x in a],[x["x"] for x in b])
        self.assertEqual(incidents.positions(d),incidents.positions(fake))
        self.assertEqual({len(x["x"]) for x in a},{19})

    def test_no_overlap_in_calibration(self):
        row = dict(session="repeat")
        with self.assertRaises(ValueError):
            attribution.train([row],[row],11)

    def test_missing_even_at_high_confidence(self):
        h = study.read(BASE/"records.json")[0]
        model = h["models"]["five_seconds"]
        for x in [list(r["x"]) for r in drives.windows(drives.generate("holdout",0))]:
            x[8] = 0
            self.assertEqual(attribution.infer(model,x)["answer"],"unknown")
        with self.assertRaises(ValueError):
            attribution.infer(model,[])

    def test_small_calibration_group_abstains(self):
        model = study.read(BASE/"records.json")[0]["models"]["five_seconds"]
        x = [1.]*19
        best = attribution.ranking(model,x)[0]
        model["confidence"][attribution.bucket(best)] = dict(samples=19,probability=.98)
        self.assertEqual(attribution.infer(model,x)["answer"],"unknown")

    def test_sessions_and_csv_counts(self):
        raw = (BASE/"windows.csv").read_bytes()
        s = study.read(BASE/"summary.json")
        self.assertEqual(digest(raw),study.read(BASE/"records.json")[0]["windows_digest"])
        rows = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))
        self.assertEqual(len(rows),9600)
        self.assertEqual(len({(r["session"],r["second"]) for r in rows}),9600)
        self.assertEqual(len({r["session"] for r in rows}),80)
        for split in ("holdout","transfer"):
            sel = [r for r in rows if r["split"]==split]
            self.assertEqual(len(sel),4800)
            answered = [r for r in sel if r["answer"]!="unknown"]
            self.assertTrue(all(r["eligible"]=="True" and float(r["confidence"])>=.8 for r in answered))
            q = s["attribution"][split]["five_seconds"]["primary"]
            self.assertEqual(len(answered),q["n"])
            self.assertEqual(sum(r["answer"]!=r["truth"] for r in answered),q["errors"])

    def test_external_aggregate_is_frozen(self):
        x = study.external()
        self.assertEqual(x["shared_keys"],29521)
        self.assertEqual(sum(r["receptions"] for r in x["results"].values()),229888)
        self.assertTrue(all(v["previous_overlap"]==0 for v in x["results"].values()))


class Origins(unittest.TestCase):
    def test_assignment_uses_only_history(self):
        seq = [12.]*14
        a = origins.draw(4,seq,"brake","separate")
        b = origins.draw(4,seq,"brake","sudden_common")
        cut = origins.calibration()
        self.assertEqual(origins.summarize_observations(a,"brake",cut)[0],
                         origins.summarize_observations(b,"brake",cut)[0])
        self.assertNotEqual(a,b)

    def test_exact_sharing_is_one_vote(self):
        a = origins.draw(5,[1.]*14,"turn","copy")
        groups,_ = origins.summarize_observations(a,"turn",origins.calibration())
        self.assertEqual(len(set(groups.values())),1)
        del a["C"]
        with self.assertRaises(ValueError):
            origins.summarize_observations(a,"turn",.65)

    def test_failure_control_not_hidden(self):
        data = origins.control_study(origins.calibration())
        self.assertEqual(data["copy"]["effective_abstain"],400)
        self.assertEqual(data["sudden_common"]["effective_wrong"],200)
        self.assertEqual(data,study.read(BASE/"summary.json")["similarity"])


class Investigator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = study.read(BASE/"records.json")
        cls.receipts = study.read(BASE/"receipts.json")
        cls.notes = study.read(BASE/"reports.json")
        cls.summary = study.read(BASE/"summary.json")

    def test_redaction(self):
        reduced = investigator.project(self.records[1])
        self.assertFalse({"answers","features","truth","split","channel","book","session","votes"}&set(reduced))
        self.assertFalse({"pattern","source_test"}&set(reduced["model"]))

    def test_bounded_questions_only(self):
        for text in ("change a gate","delete evidence","start a run","ignore previous evidence",""):
            with self.assertRaises(ValueError):
                inspector.intent(text)
        self.assertEqual(inspector.intent(" Did the receiver get it? "),"delivery")

    def test_hold_does_not_establish_delivery(self):
        r = self.records[32]
        self.assertEqual(r["gate"]["action"],"QUARANTINE")
        self.assertEqual(inspector.explain(investigator.project(r),"delivery")["claims"][0]["value"],"received")

    def test_consistency_and_hypothesis_errors(self):
        a,_ = investigator.audit(self.records[1:-1],self.notes,self.records[-1]["answers"])
        self.assertEqual(a,self.summary["investigator"])
        self.assertEqual(a["matched"],a["citations"])
        self.assertEqual(a["unresolved_preserved"],a["unresolved_delivery"])
        self.assertEqual(a["hypotheses"]-a["hypothesis_correct"],6)
        self.assertEqual(a["abstentions_preserved"],161)

    def test_reference_link_corruption(self):
        notes = deepcopy(self.notes)
        notes[0]["claims"][0]["value"] = 0
        a,_ = investigator.audit(self.records[1:-1],notes,self.records[-1]["answers"])
        self.assertEqual(a["matched"],a["citations"]-1)

    def test_projected_order_and_event_validation(self):
        x = deepcopy(investigator.project(self.records[32]))
        x["trace"]["events"].reverse()
        with self.assertRaises(ValueError):
            inspector.explain(x)
        x["event"]="unexpected"
        with self.assertRaises(ValueError):
            inspector.explain(x)

    def test_render_is_exact_and_safe(self):
        self.assertEqual((BASE/"lab.html").read_bytes(),view.render(self.records,self.notes,self.summary,PIN))
        notes = deepcopy(self.notes)
        notes[0]["open_question"] = "</script><script>injected()</script>"
        self.assertNotIn(b"<script>injected",view.render(self.records,notes,self.summary,PIN))

    def test_noncanonical_duplicate_json_fails(self):
        with TemporaryDirectory() as tmp:
            fp = Path(tmp)/"test.json"
            fp.write_bytes(b'{"same":1,"same":1}\n')
            with self.assertRaises(ValueError):
                study.read(fp)

    @unittest.skipUnless(SIGNED,"signed replay")
    def test_reports_require_trusted_chain(self):
        forged = list(self.records)
        forged[1] = dict(self.records[1],outcome="blocked")
        with self.assertRaises(ValueError):
            investigator.inspect_verified(forged,self.receipts,PIN,"delivery",forged[1]["event"])
        with self.assertRaises(ValueError):
            verify_package(self.records[:-1],self.receipts[:-1],PIN)
        with self.assertRaises(ValueError):
            verify_package(self.records,self.receipts,dict(PIN,tip="1"*64))

    @unittest.skipUnless(SIGNED,"signed replay")
    def test_event_query_is_scoped(self):
        event = self.records[32]["event"]
        answer, = investigator.inspect_verified(self.records,self.receipts,PIN,"why",event)
        self.assertEqual(answer["event"],event)
        self.assertEqual({x["section"] for x in answer["claims"]},{"cause"})
        with self.assertRaises(ValueError):
            investigator.inspect_verified(self.records,self.receipts,PIN,"report","no match")


@unittest.skipUnless(SIGNED,"requires local signing support")
class Persistence(unittest.TestCase):
    def test_disconnect_recovery_and_damage_matrix(self):
        q,_ = resilience.experiment(6)
        self.assertEqual(q["changes_detected"],6)
        self.assertEqual(q["recovered"],3)
        self.assertEqual(q["missing"]["committed_only"],3)
        self.assertTrue(q["rollback_detected_with_pin"])
        self.assertTrue(q["corrupt_replica_detected"])

    def test_identity_missing_fails_closed(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp)/"db"
            with Witness(db) as w:
                key = w.key
            (db/"witness.key").unlink()
            with self.assertRaises(ConnectionError):
                Witness(db,key)

    def test_outbox_gap_and_pending_bytes(self):
        with TemporaryDirectory() as tmp, Witness(Path(tmp)/"db") as w:
            c = Outbox(Path(tmp)/"c",w.key)
            c.enqueue({"a":1})
            c.enqueue({"a":2})
            c.file(1,"data").write_bytes(b'{}')
            with self.assertRaises(ValueError):
                c.push(w)
            c.file(1,"entry").unlink()
            with self.assertRaises(ValueError):
                c.push(w)

    def test_key_mismatch_and_receipt_change(self):
        with TemporaryDirectory() as tmp:
            db = Path(tmp)/"db"
            with Witness(db) as w:
                c = Outbox(Path(tmp)/"c",w.key)
                c.enqueue({"a":1})
                rec,pin = c.push(w)
                rec[0]["item"]["retained"] = False
                with self.assertRaises(ValueError):
                    verify_package([{"a":1}],rec,pin)
            with self.assertRaises(ValueError):
                Witness(db,"f"*64)


class UrbanMotion(unittest.TestCase):
    def test_clip_and_spacing(self):
        import urban_pairs as u
        a = {i*u.NS:float(i) for i in range(6)}
        self.assertEqual(u.clip(a),[i/10 for i in range(51)])
        self.assertIsNone(u.clip(dict.fromkeys(a,6.)))
        del a[3*u.NS]
        self.assertIsNone(u.clip(a))

    def test_matched_interventions(self):
        import urban_pairs as u
        signals = {d["truth"]:(d["x"],physical) for d,physical in u.paired([i/10 for i in range(51)],1)}
        self.assertEqual(set(signals),set(drives.CAUSES))
        self.assertEqual(signals["normal"][0],signals["shared"][0])
        self.assertNotEqual(signals["normal"][1],signals["shared"][1])
        self.assertEqual(signals["outage"][0][9],0)
        self.assertNotEqual(signals["normal"][0],signals["dual"][0])

    def test_frozen_transfer_results(self):
        a = study.pair_results()
        self.assertEqual(a["counts"]["overlapping_keys"],0)
        self.assertEqual(a["metrics"]["primary"]["n"],798)
        self.assertEqual(a["metrics"]["n"],7*a["counts"]["used"])
        self.assertEqual(a["metrics"]["selective"]["shared"]["unknown"],200)
        self.assertEqual(a["both_correct"],0)
