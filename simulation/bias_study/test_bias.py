"""Targeted regression tests for the study, including adverse controls."""
import unittest
from pathlib import Path
from dataclasses import replace
from rules import Packet, SLOTS,vote,dispersion,original_check
from bias_simulation import prepare,visible,drives,channels,session,decide,HERE
from score import twins
from external import lookup,decide as external_decide,compute
from later import review,session as later_session,LIMITS
from bias_audit import read,load
import archive_review

MODEL,CUTS=prepare()
FOLDER=HERE/"results"

class ObserverTests(unittest.TestCase):
    def setUp(self):
        self.base=(12.,12.)
        self.past=(12.,)*5
        self.four={m:Packet(20,(12.8+i*.15,12.7+i*.15),(0.,0.),(12.,)*5)
                   for i,m in enumerate(SLOTS)}
    def result(self):
        return vote("brake",self.base,self.base,self.past,self.four,40,CUTS)
    def test_full(self):
        self.assertTrue(all(self.result().values()))
    def test_partial_deadline(self):
        self.four["A"]=replace(self.four["A"],delay=41)
        q=self.result()
        self.assertFalse(q["previous"])
        self.assertTrue(q["three"])
        self.four["B"]=replace(self.four["B"],delay=41)
        self.assertFalse(any(self.result().values()))
    def test_reference_fault(self):
        self.four={k:replace(v,control=(.34,.36)) for k,v in self.four.items()}
        q=self.result()
        self.assertTrue(q["three"])
        self.assertFalse(q["reference"])
        self.assertFalse(q["combined"])
    def test_reference_unavailable(self):
        self.four={k:replace(v,control=None) for k,v in self.four.items()}
        self.assertFalse(self.result()["reference"])
    def test_history_constant(self):
        self.four={k:replace(v,past=(sum(v.target)*.5,)*5) for k,v in self.four.items()}
        q=self.result()
        self.assertTrue(q["reference"])
        self.assertFalse(q["history"])
    def test_history_too_short(self):
        self.past=(None,12.,12.,None,None)
        self.assertFalse(self.result()["history"])
    def test_copies(self):
        self.four=dict.fromkeys(SLOTS,self.four["A"])
        self.assertFalse(any(self.result().values()))
    def test_wrong_member(self):
        self.four["X"]=self.four["A"]
        with self.assertRaises(ValueError):
            self.result()
    def test_bad_delay(self):
        self.four["A"]=replace(self.four["A"],delay=-1)
        with self.assertRaises(ValueError):
            self.result()
    def test_bad_value(self):
        self.four["B"]=replace(self.four["B"],control=(float("nan"),0.))
        with self.assertRaises(ValueError):
            self.result()
    def test_old_check(self):
        self.assertEqual(self.result()["previous"],original_check(self.base,self.base,self.four,"brake",CUTS[4]))
    def test_shift_invariance(self):
        a=[x.target for x in self.four.values()]
        for m in (3,4):
            self.assertAlmostEqual(dispersion(a[:m]),dispersion([(x+.9,y+.9) for x,y in a[:m]]))
    def test_twins(self):
        t=twins(CUTS)
        for q in t.values():
            self.assertEqual(q["answers"],2*q["wrong"])
        self.assertEqual(t,load(FOLDER,"summary")["twins"])

class LateTests(unittest.TestCase):
    def test_boundary(self):
        s=(drives.Reading(10,1040,2.,3.),)
        self.assertTrue(visible(s,10,40))
        for t in (41,50,60,80,100,101):
            shifted=(replace(s[0],seen_ms=1000+t),)
            self.assertFalse(visible(shifted,10,40))
            self.assertEqual(bool(visible(shifted,10,100)),t<=100)
    def test_later_state_invisible(self):
        d=later_session("changed",0)
        x=review(MODEL,d.local,d.radio,d.axis,190,LIMITS)
        alt=[replace(q,state=9999.) if q.tick>190 else q for q in d.local]
        self.assertEqual(x,review(MODEL,alt,d.radio,d.axis,190,LIMITS))
        self.assertEqual((x[40]["answer"],x[100]["answer"]),("unknown","dual"))
    def test_reversed_time(self):
        with self.assertRaises(ValueError):
            visible([drives.Reading(10,999,1.,1.)],10,100)
    def test_held_answer(self):
        d=later_session("route",0)
        done=0
        for s in range(1,121):
            vals=review(MODEL,d.local,d.radio,d.axis,s*10,LIMITS)
            if vals[40]["answer"]!="unknown":
                done+=1
                self.assertTrue(all(q==vals[40] for q in vals.values()))
        self.assertGreater(done,0)
    def test_preserved_mistake(self):
        d=later_session("route",32)
        q=review(MODEL,d.local,d.radio,d.axis,780)
        self.assertEqual((d.truth[77],q[100]["answer"]),("normal","local"))
    def test_archive(self):
        data=archive_review.run(None)
        self.assertEqual(data,load(FOLDER,"archive"))
        self.assertEqual(data["summary"]["unknown_outcome"],98)
        e=data["windows"][156]
        self.assertEqual((e["ms40"],e["ms100"],e["outcome"]),("unknown","external","unknown"))
    def test_record_sample(self):
        for k in ("changed","route","smooth"):
            r=read(FOLDER,k)
            for i,s in ((0,1),(11,62),(73,33),(119,120)):
                q=decide(session(k,i),i,s,MODEL,CUTS)
                self.assertEqual({k:str(v) for k,v in q.items()},r[120*i+s-1])

class ExternalTests(unittest.TestCase):
    def test_no_future(self):
        s=([120000000],{120000000:(10.,3.)})
        self.assertIsNone(lookup(s,119000000))
        self.assertIsNone(lookup(s,620000001))
        self.assertEqual(lookup(s,620000000),(.5,(10.,3.)))
    def test_conflict(self):
        self.assertIsNone(lookup(([100,200],{100:(0,0),200:None}),300))
    def test_projection(self):
        p=(.5,(10.,5.))
        self.assertIsNone(external_decide((12.5,5.),p,"short"))
        self.assertTrue(external_decide((12.5,5.),p,"long"))
        self.assertFalse(external_decide((12.5,5.),p,"project"))
    def test_collapse(self):
        def make(speed,mid):
            return dict(sender_id="veh_1",sendTime=1000,rcvTime=1100,messageID=mid,attacker=0,
                        sender=dict(spd=speed,acl=0.),receiver=dict(spd=0.,acl=0.))
        rows=[("veh_2",make(10.,3)),("veh_3",make(10.,3)),("veh_3",make(3.,4)),("veh_2",make(2.,4))]
        s,keys=compute(rows)
        self.assertEqual((s["unique"],s["conflicts"],s["scores"]["short"]["eligible"]),(2,1,1))
        self.assertEqual(s["scores"]["long"]["unmatched_negative"],1)

if __name__=="__main__":
    unittest.main()
