"""Repeatable tests of the software-only trials, comparisons and receipts."""
import importlib.util
import json
import unittest
from dataclasses import asdict,replace
from pathlib import Path
from tempfile import TemporaryDirectory

from can_review import recurrence
from simulate import EXAMPLE,EXAMPLE_KEYS
from verdicttrace import ghosttrace
from verdicttrace.bench.data import Frame
from verdicttrace.sim import ambiguity,fleet,followup,motion,scenes,study

HAS_SIG = importlib.util.find_spec("cryptography") is not None


class History(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drive = scenes.Drive(51,0,"brake")
        cls.rows = cls.drive.stream("active","radio")
        cls.cases = {r.truth["family"]:r for r in cls.drive.scenes()}

    def test_motion_integration(self):
        for a in motion.AXES:
            for profile in ("active","calm","abrupt"):
                raw = scenes.Drive(99,3,a).trajectories[profile]
                self.assertTrue(all(y[1]>x[1] for x,y in zip(raw,raw[1:])))
                self.assertAlmostEqual((raw[-1][2]-raw[0][2])*motion.SIGN[a],
                                       .05*sum(v[3] for v in raw[1:]))

    def test_time_order(self):
        self.assertEqual(motion.visible(self.rows[::-1]),self.rows)
        with self.assertRaises(ValueError):
            replace(self.rows[-1],seen=999)
        with self.assertRaises(ValueError):
            replace(self.rows[-1],state=float("nan"))

    def test_causal_boundary(self):
        x = replace(self.rows[-1],seen=1040)
        self.assertTrue(motion.visible((*self.rows[:-1],x)))
        self.assertFalse(motion.visible((*self.rows[:-1],replace(x,seen=1041))))
        extra = replace(x,t=1001,rate=100.)
        self.assertEqual(motion.visible((*self.rows,extra)),self.rows)

    def test_conflict_and_duplicates(self):
        self.assertEqual(motion.visible((*self.rows,self.rows[-1])),self.rows)
        self.assertFalse(motion.visible((*self.rows,replace(self.rows[-1],rate=80.))))

    def test_broken_history(self):
        short = motion.visible(self.cases["history_gap"].radio)
        self.assertEqual(len(short),1)
        self.assertIsNone(motion.discrepancy(short,"brake"))
        split = (*self.rows[:-1],replace(self.rows[-1],actor=5_000_000))
        self.assertEqual(len(motion.visible(split)),1)

    def test_cadence(self):
        self.assertEqual(len(self.cases["faster_local"].local),21)
        self.assertEqual(len(self.cases["genuine"].local),11)

    def test_equivalent_evidence(self):
        for key1,key2 in (("sensor_error","distortion"),("local_blind","radio_only"),
                          ("genuine","shared_error")):
            a,b = self.cases[key1],self.cases[key2]
            self.assertEqual((a.local,a.radio),(b.local,b.radio))
            self.assertNotEqual(a.truth,b.truth)

    def test_matched_group(self):
        self.assertEqual(len(self.cases),14)
        self.assertEqual(len({s.event for s in self.cases.values()}),14)
        self.assertEqual(len({s.channel["mode"] for s in self.cases.values()}),1)
        self.assertNotEqual(scenes.Drive(51,0,"brake",phase="calibration").base,self.drive.base)

    def test_event_join(self):
        s = self.cases["other_actor"]
        a,b = [motion.evaluate(x,"brake",1) for x in (s.local,s.radio)]
        self.assertTrue(motion.decide(a,b,"clock",1).joined)
        self.assertFalse(motion.decide(a,b,"track",1).joined)
        self.assertFalse(motion.decide(a,b,"radio",1).joined)

    def test_track_geometry(self):
        l = motion.evaluate(self.rows,"brake",1)
        for rows in [[replace(x,position=x.position+2.) for x in self.rows],
                     [replace(x,lane=x.lane+1) for x in self.rows]]:
            self.assertFalse(motion.decide(l,motion.evaluate(rows,"brake",1),"track",1).joined)

    def test_no_radio(self):
        p = motion.evaluate((),"turn",1)
        self.assertEqual(motion.decide(p,p,"track",1).action,"NO_INPUT")
        self.assertFalse(followup.cautious(p,p,"turn",1)[1])

    def test_cautious_second_view(self):
        s = self.cases["distortion"]
        a,b = [motion.evaluate(x,"brake",1) for x in (s.local,s.radio)]
        self.assertEqual(followup.cautious(a,b,s.axis,.4)[0].action,"QUARANTINE")
        d,queued = followup.cautious(motion.evaluate((),"brake",1),b,s.axis,.4)
        self.assertTrue(queued)
        self.assertEqual(d.action,"ALLOW")

    def test_method_validation(self):
        p = motion.evaluate((),"turn",1)
        with self.assertRaises(ValueError):
            motion.decide(p,p,"bad",1)
        with self.assertRaises(ValueError):
            motion.evaluate((),"drive",1)

    def test_new_controls(self):
        fresh = list(followup.additional(self.drive,self.cases))
        self.assertEqual(len(fresh),2)
        self.assertEqual(fresh[0].truth["validity"],"valid")
        self.assertEqual(fresh[1].local,())
        self.assertFalse({x.event for x in fresh} & {x.event for x in self.cases.values()})


@unittest.skipUnless(HAS_SIG,"optional cryptography library")
class Witnesses(unittest.TestCase):
    def setUp(self):
        self.o = fleet.Observers()
        self.votes = [self.o.issue(m,"example","turn",True) for m in fleet.SLOTS]

    def tally(self,vs):
        return fleet.tally(self.o.book,self.o.epoch,"example","turn",vs)

    def test_registration(self):
        bad = dict(self.o.book,D=self.o.book["A"])
        with self.assertRaises(ValueError):
            fleet.validate_book(bad)
        with self.assertRaises(ValueError):
            fleet.validate_book({})

    def test_retry_cannot_reach_quorum(self):
        v = self.tally([self.votes[0]]*3)
        self.assertEqual((v["status"],v["yes"],v["excluded"]),("insufficient",1,{"duplicate":2}))

    def test_equivocation_is_order_independent(self):
        more = self.votes+[self.o.issue("A","example","turn",False)]
        a = self.tally(more)
        self.assertEqual(a,self.tally(more[::-1]))
        self.assertEqual(a["conflicts"],["A"])
        self.assertEqual((a["yes"],a["no"]),(3,0))

    def test_invalid_cannot_cancel_valid(self):
        v = self.tally(self.votes+[replace(self.votes[0],supports=False)])
        self.assertEqual(v["yes"],4)
        self.assertEqual(v["excluded"],{"invalid":1})

    def test_wrong_context(self):
        for event,axis in (("different","turn"),("example","brake")):
            self.assertEqual(self.tally([self.o.issue("A",event,axis,True)])["excluded"],{"context":1})
        self.assertEqual(fleet.tally(self.o.book,"next","example","turn",self.votes)["excluded"],{"context":4})

    def test_freshness(self):
        votes = [self.o.issue(k,"example","turn",True,t=t,arrival=r)
                 for k,t,r in (("A",970,1040),("B",969,1030),("C",1000,1041),("D",998,990))]
        self.assertEqual(self.tally(votes)["excluded"],{"late":2,"stale":1})

    def test_fault_conditions(self):
        for c in fleet.CASES:
            v = self.o.sample("event","brake",[6.]*4,c)["verdict"]
            expected = ("split" if c=="two_dissent" else "insufficient"
                        if c in ("two_absent","three_copies") else "support")
            self.assertEqual(v["status"],expected)
            self.assertEqual(v["envelopes"],v["yes"]+v["no"]+sum(v["excluded"].values()))

    def test_all_vote_patterns(self):
        from itertools import product
        for bits in product((False,True),repeat=4):
            votes = [self.o.issue(k,"example","turn",b) for k,b in zip(fleet.SLOTS,bits)]
            self.assertEqual(self.tally(votes)["status"],["oppose","oppose","split","support","support"][sum(bits)])

    def test_local_gate_unchanged_by_votes(self):
        a,b = study.make_batch(5,1,None),study.make_batch(5,1,self.o)
        self.assertEqual([r["methods"] for r in study.flatten(a)],[r["methods"] for r in study.flatten(b)])


class Results(unittest.TestCase):
    def test_collision_histories(self):
        rows = study.flatten(study.make_batch(511,1,None))
        result = ambiguity.analyze(rows)
        self.assertEqual(result["all"]["eligible"],26)
        self.assertEqual(result["all"]["forced_errors"],4)
        self.assertEqual(result["selected"]["forced_errors"],6)
        with self.assertRaises(ValueError):
            ambiguity.collision_summary(rows,votes=True)

    def test_collision_partition_bound(self):
        stats=json.loads((EXAMPLE/"summary.json").read_bytes())["ambiguity"]
        for m in ("all","selected"):
            self.assertLessEqual(stats[m+"_votes"]["forced_errors"],stats[m]["forced_errors"])
            self.assertEqual(stats[m]["eligible"]+stats[m]["no_current"],1680)
        self.assertEqual(stats["all"]["forced_errors"]-stats["all_votes"]["forced_errors"],90)

    def test_recurrence_boundaries(self):
        a,b = Frame(1,b"a"),Frame(2,b"a")
        self.assertEqual(recurrence(set(),[a,b,a,a],2),[1,1,2,2])
        self.assertEqual(recurrence({a},[a,b,a]),[0,1,0])
        self.assertEqual(recurrence(set(),[b]),[1])
        with self.assertRaises(ValueError):
            recurrence(set(),[],0)

    def test_reference_receipts(self):
        for folder,anchor in zip((EXAMPLE,EXAMPLE/"followup"),EXAMPLE_KEYS):
            self.assertTrue(ghosttrace.verify(folder,pin=anchor["pin"])["ok"])

    def test_label_is_not_a_feature(self):
        batch = study.make_batch(712,1,None)
        row = batch[1]["cases"][0]
        batch[-1]["answers"][row["event"]]["validity"]="fault"
        with self.assertRaises(ValueError):
            study.check_batch(batch)

    def test_no_unsigned_votes(self):
        batch = study.make_batch(22,1,None)
        self.assertIsNone(study.summarize(study.flatten(batch))["fleet"])
        batch[1]["cases"][0]["fleet"] = {}
        with self.assertRaises(ValueError):
            study.check_batch(batch)

    def test_refuse_changed_receipt(self):
        with TemporaryDirectory() as t:
            path = Path(t)
            a = ghosttrace.seal(path,study.make_batch(88,1,None),retain=False)
            f = path/"records/0002.json"
            f.write_bytes(f.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                study.verify_and_grade(path,**a)

    def test_counting(self):
        for ref,k in ((EXAMPLE,"methods"),(EXAMPLE/"followup","overall")):
            r = json.loads((ref/"summary.json").read_bytes())
            for v in r[k].values():
                self.assertEqual(sum(a["n"] for a in v.values()),r["n"])
                for a in v.values():
                    self.assertEqual(sum(a[c] for c in study.OUTCOMES),a["n"])
                    self.assertLessEqual(a["blocked"]+a["hold_but_arrived"],a["requested"])
                    self.assertLessEqual(a["no_input"],a["unknown"])

    def test_matched_measures(self):
        r = json.loads((EXAMPLE/"summary.json").read_bytes())
        for m,tbl in r["comparisons"].items():
            for k,v in tbl.items():
                self.assertEqual(v["additional"]-v["avoided"],
                                 r["methods"]["track"][k]["blocked"]-r["methods"][m][k]["blocked"])
        self.assertEqual(r["fleet"]["wrong"],r["fleet"]["by_family"]["shared_error"]["wrong"])

    def test_review_excludes_hold(self):
        r = json.loads((EXAMPLE/"followup/summary.json").read_bytes())
        for k,x in r["overall"]["cautious"].items():
            self.assertLessEqual(x["review"]+x["requested"]+x["no_input"],x["n"])
            self.assertEqual(x["blocked"],sum(r["pairs"][k].get(v,0) for v in ("both","cautious_only")))

    def test_reference_ignored_hold_is_a_receipt_not_a_block(self):
        folder = EXAMPLE/"followup/records"
        block = json.loads((folder/"0032.json").read_bytes())
        labels = json.loads((folder/"0062.json").read_bytes())["answers"]
        r = next(x for x in block["cases"] if x["event"]=="04bcf8de37bfadb0667ba108")
        self.assertEqual(labels[r["event"]]["validity"],"valid")
        result = r["methods"]["cautious"]
        self.assertEqual(result["decision"]["action"],"QUARANTINE")
        self.assertEqual(result["capture"]["events"],[["forward",1041],["receive",1053]])
        self.assertEqual(result["delivery"],"received")

    def test_new_folder_required(self):
        with TemporaryDirectory() as t:
            with self.assertRaises(FileExistsError):
                study.run(Path(t))

    def test_separate_trial_sets(self):
        a,b = [set(json.loads((d/"records/0062.json").read_bytes())["answers"])
               for d in (EXAMPLE,EXAMPLE/"followup")]
        self.assertFalse(a & b)
        self.assertEqual((len(a),len(b)),(1680,1920))


if __name__=="__main__":
    unittest.main()
