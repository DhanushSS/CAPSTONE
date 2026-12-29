"""Fast tests for pinned readers, data isolation, calibration, models and triage."""
import hashlib
import io
import json
import math
from pathlib import Path
from dataclasses import replace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from verdicttrace.bench.page import render
from verdicttrace.bench import data as d, models as m, metrics as met, evaluate as ev
from benchmark import FULL, HOME

HEADER="timestamp,arbitration_id,dlc,data0,data1,data2,data3,data4,data5,data6,data7,label"
ROW="12.120,012,8,0,0,A,0,0,0,0,0,0"
CAM=dict(rcvTime=1_001_000_000,sendTime=1_000_000_000,sender_alias=3,
         sender_id="test",messageID=7,attacker=0,sender=dict(pos="0,2,0",spd=11.,acl=.2))


class PublicReaders(unittest.TestCase):
    def test_one_digit_hex(self):
        cap=d.read_can_stream(io.StringIO(HEADER+"\n"+ROW),False)
        self.assertEqual(cap.frames[0].payload[2],10)
        self.assertEqual(cap.truth,[0])

    def test_invalid_can(self):
        for bad in [ROW.replace(",A,",",G,"),ROW.replace(",8,",",4,"),ROW+",extra",
                    ROW.replace("12.120","nan"),ROW[:-1]+"2"]:
            with self.assertRaises(ValueError):
                d.read_can_stream(io.StringIO(HEADER+"\n"+bad),False)

    def test_frame_excludes_annotation_and_time(self):
        s=HEADER+",Attack_Type\n"+ROW+",Normal\n"+ROW.replace("12.120","1.1")[:-1]+"1,Test"
        cap=d.read_can_stream(io.StringIO(s),True)
        self.assertEqual(cap.frames[0],cap.frames[1])
        self.assertEqual(cap.reversals,1)

    def test_pinned_hash_and_offline_behavior(self):
        with TemporaryDirectory() as t:
            spec=d.Source("offline","test",3,hashlib.sha256(b"abc").hexdigest())
            with self.assertRaises(FileNotFoundError):
                d.acquire(Path(t),spec)
            path=Path(t)/"test"
            path.write_bytes(b"abc")
            self.assertEqual(d.acquire(t,spec),path)
            path.write_bytes(b"def")
            with self.assertRaises(ValueError):
                d.acquire(t,spec,True)
            self.assertEqual(path.read_bytes(),b"def")

    def test_retrieve_and_reuse_verified_cache(self):
        spec=d.Source("1","sample.zip",3,hashlib.sha256(b"abc").hexdigest())
        response=io.BytesIO(b"abc")
        response.geturl=lambda: spec.url
        with TemporaryDirectory() as t, patch("urllib.request.urlopen", return_value=response) as fetch:
            path=d.acquire(t,spec,True)
            self.assertEqual(path.read_bytes(),b"abc")
            self.assertEqual(path,d.acquire(t,spec,True))
            fetch.assert_called_once()
            self.assertEqual(fetch.call_args[0][0].full_url,spec.url)

    def test_reject_bad_download_without_leaving_stale_cache(self):
        spec=d.Source("1","sample.zip",3,hashlib.sha256(b"abc").hexdigest())
        with TemporaryDirectory() as t:
            for payload in (b"ab",b"xyz",b"abcd"):
                response=io.BytesIO(payload)
                response.geturl=lambda: spec.url
                with patch("urllib.request.urlopen", return_value=response), self.assertRaises(ValueError):
                    d.acquire(t,spec,True)
                self.assertEqual(list(Path(t).iterdir()),[])

    def test_cam_formats(self):
        x,y,k=d.decode_cam(CAM)
        z,_,_=d.decode_cam(dict(CAM,sender=dict(CAM["sender"],pos=[0,2,0])))
        self.assertEqual(x,z)
        self.assertEqual(x.speed,11)
        self.assertNotIn("attacker",vars(x))

    def test_malformed_cam(self):
        for change in (dict(rcvTime=0),dict(attacker=True),dict(attacker=2),dict(sendTime=1.2),
                       dict(sender=dict(CAM["sender"],pos="1,2")),
                       dict(sender=dict(CAM["sender"],spd=math.nan))):
            with self.assertRaises(ValueError):
                list(d.ordered_messages([dict(CAM,**change)]))

    def test_receiver_time_order(self):
        with self.assertRaises(ValueError):
            list(d.ordered_messages([CAM,dict(CAM,rcvTime=1_000_000_000)]))

    def test_identity_label_invariance(self):
        first=d.decode_cam(CAM)[0]
        second=d.decode_cam(dict(CAM,attacker=1,sender_id="other",messageID=19,
                                 sender_alias=4,answer="bad"))[0]
        self.assertEqual(m.contextual_features(first,{},{}),m.contextual_features(second,{},{}))

    def test_clock_and_alias(self):
        x=d.decode_cam(CAM)[0]
        y=replace(x,received_ns=x.received_ns+100_000_000,sent_ns=x.sent_ns+100_000_000,speed=12)
        p={}
        self.assertFalse(m.motion_features(x,p)[2])
        self.assertFalse(m.motion_features(replace(y,alias=77),p)[2])
        self.assertAlmostEqual(m.motion_features(y,p)[3],10)
        self.assertFalse(m.motion_features(y,p)[2])

    def test_causal_memory_expires(self):
        x=d.decode_cam(CAM)[0]
        past,peaks={},{}
        def sample(t,acc):
            return m.contextual_features(replace(x,received_ns=x.received_ns+t*10**9,
                sent_ns=x.sent_ns+t*10**9,accel=acc),past,peaks)
        sample(0,0)
        self.assertEqual(sample(1,8)[-1],8)
        for t in range(2,7):
            self.assertEqual(sample(t,0)[-1],8)
        self.assertEqual(sample(7,0)[-1],0)
        self.assertEqual(sample(20,0)[2],0)


class Scores(unittest.TestCase):
    def test_undefined_rates(self):
        self.assertIsNone(met.metrics([0,0],[0,0])["recall"])
        self.assertIsNone(met.metrics([1,1],[0,0])["precision"])

    def test_calibration_preserves_ties(self):
        cut=met.calibrate_control([.2,.3,.5,.5],.25)
        self.assertGreater(cut,.5)
        self.assertTrue(met.validation_cut([0,0,1],[1,1,1],.01)>1)

    def test_validation_only(self):
        scores=[.1,.8,.8,.9]
        self.assertEqual(met.validation_cut([0,0,1,1],scores,.01),.9)
        with self.assertRaises(ValueError):
            met.validation_cut([0,0],[1,2],.01)

    def test_disjointness(self):
        left=ev.Split([],[],["key"],1)
        with self.assertRaises(ValueError):
            ev.disjoint(left,left)

    def test_duplicate_reception_weights(self):
        a=ev.Split([],[],["a","a","b"],2)
        self.assertEqual(a.weights,[.5,.5,1.])
        self.assertEqual(met.metrics([0,0,1],[0,1,1],a.weights)["total"],2)

    def test_byte_model(self):
        f=d.Frame(1,bytes(8))
        model=m.ByteModel([f]*100)
        self.assertLess(model.score(f),model.score(d.Frame(2,bytes(8))))
        with self.assertRaises(ValueError):
            model.score(d.Frame(1,bytes(7)))

    def test_weighted_tree_and_json(self):
        x=[(1,),(1,),(2,),(2,)]
        model=m.fit_tree(x,[0,0,1,1],min_rows=1)
        self.assertEqual([m.tree_score(json.loads(json.dumps(model)),r) for r in x],[0,0,1,1])
        self.assertAlmostEqual(m.fit_tree(x,[0,0,1,1],[1,1,2,2],depth=0)["score"],2/3)

    def test_mixed_validation_bound(self):
        classifier={"feature":0,"cut":0,"low":{"score":0},"high":{"score":1}}
        a=ev.Split([(0,),(1,)],[0,1],["a","b"],1)
        b=ev.Split([(1,),(1,)],[0,1],["c","d"],1)
        threshold,both=ev.mixed_cut(classifier,[a,b])
        self.assertGreater(threshold,1)
        self.assertTrue(all(x["fp"]==0 for x in both))


class Triage(unittest.TestCase):
    def test_case_boundaries(self):
        ns=10**9
        routes=[(1,1,0),(1,1,ns),(1,2,ns),(1,1,ns+1),(1,1,ns+2),(2,1,ns+3),(2,1,4*ns)]
        self.assertEqual(ev.bundle_review(routes,[1,1,1,0,1,1,1]),[[0,1],[2],[4],[5],[6]])

    def test_max_span(self):
        self.assertEqual([len(x) for x in ev.bundle_review(
            [(1,1,t*10**9) for t in range(16)], [1]*16)],[11,5])

    def test_evidence_coverage(self):
        groups=ev.bundle_review([(1,1,t) for t in range(6)],[1,1,0,1,1,1])
        self.assertEqual([j for g in groups for j in g],[0,1,3,4,5])
        detail=ev.describe_bundles(groups,[0,1,0,0,0,0])
        self.assertEqual((detail["mixed"],detail["all_negative"]),(1,1))

    def test_published_counts_reconcile(self):
        result=json.loads((HOME/"results/benchmark.json").read_bytes())
        radio=result["radio"]
        for obj in [radio,*radio["transfer"].values()]:
            n=obj["test"]["receptions"]
            for a in obj["policies"].values():
                z=a["test"]
                self.assertEqual(z["tn"]+z["tp"]+z["fp"]+z["fn"],n)
            h=obj["policies"]["five_seconds"]
            self.assertEqual(h["queued_only"],h["bundles"]["items"])
            self.assertEqual(h["queued_only"],sum(h["review_inclusive"][k]-h["test"][k] for k in ("fp","tp")))

    def test_frozen_reference_manifest(self):
        ref=json.loads((HOME/"results/benchmark.json").read_bytes())
        self.assertEqual([src["sha256"] for src in ref["sources"]],[s.sha256 for s in FULL])
        self.assertEqual(ref["radio"]["cross_partition_broadcast_overlap"],0)
        self.assertEqual(ref["can"]["normal"],100000)


class Report(unittest.TestCase):
    def test_full_and_quick_navigation(self):
        ref=json.loads((HOME/"results/benchmark.json").read_bytes())
        with TemporaryDirectory() as t:
            path=Path(t)/"benchmark.html"
            for quick in (False,True):
                if quick:
                    for key in ("urban","urban_stop"):
                        del ref["radio"]["transfer"][key]
                    ref["sources"]=ref["sources"][:3]
                render(ref,path)
                page=path.read_text(encoding="utf-8")
                if not quick:
                    self.assertEqual(page,(HOME/"results/benchmark.html").read_text(encoding="utf-8"))
                keys=["highway",*ref["radio"]["transfer"]]
                self.assertEqual(page.count('class="tab"'),len(keys))
                self.assertEqual(page.count(' checked>'),1)
                self.assertNotIn("<script",page)
                for k in keys:
                    self.assertIn(f'<label for="view-{k}">',page)
                    self.assertIn(f'#view-{k}:checked ~ .set.{k}',page)
                    self.assertIn(f'<div class="set {k}">',page)
                self.assertEqual("5,151 review cases" in page,not quick)


if __name__=="__main__":
    unittest.main()
