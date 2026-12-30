"""Unit and integration checks. Run with python3 extension/test_extension.py."""
from dataclasses import replace
from pathlib import Path
from itertools import permutations
import gzip, math, json, unittest
from advisory import *
from verdicttrace.lab import drives, origins
from verdicttrace.lab.drives import Reading
from witness import add_evidence,check,direction
from features import observe
from replay import replay
import road
R=HERE/"results"

class FeatureChecks(unittest.TestCase):
    def setUp(self):
        self.drive=drives.generate("holdout",1)
    def test_matching_base(self):
        d=self.drive
        for q in drives.windows(d):
            x=observe(d.local,d.radio,d.axis,10*q["second"])
            self.assertEqual(x[:19],q["x"])
            self.assertEqual(len(x),79)
    def test_future_and_late(self):
        d=self.drive
        tick=30
        x=observe(d.local,d.radio,d.axis,tick)
        changed=tuple(replace(z,rate=9876.) if z.tick>tick else z for z in d.local)
        self.assertEqual(observe(changed,d.radio,d.axis,tick),x)
        late=tuple(replace(z,seen_ms=3041) if z.tick==30 else z for z in d.local)
        self.assertEqual(observe(late,d.radio,d.axis,30)[8],0.)
        on_time=tuple(replace(z,seen_ms=3040) if z.tick==30 else z for z in d.local)
        self.assertEqual(observe(on_time,d.radio,d.axis,30),x)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            observe([Reading(3,315,float("nan"),.2)],[],"turn",3)
        with self.assertRaises(ValueError):
            observe([],[],"unknown",3)
    def test_same_world(self):
        d=self.drive
        twin=replace(d,states=tuple(0. for _ in d.states),truth=tuple("shared" for _ in d.truth),session="elsewhere")
        self.assertEqual(observe(d.local,d.radio,d.axis,600),observe(twin.local,twin.radio,twin.axis,600))
    def test_steady_ramps(self):
        z=[Reading(i,i*100+1,20-.1*i,1.) for i in range(51)]
        v=observe(z,z,"brake",50)
        self.assertEqual(v[0],0.)
        self.assertTrue(all(x==0. for x in v[19:]))
    def test_stress_motion(self):
        d=road.make(18)
        self.assertEqual(d,road.make(18))
        self.assertEqual(set(d.truth),set(LABELS))
        self.assertTrue(all(math.isfinite(s) for s in d.states))
        self.assertEqual(len(list(drives.windows(d))),120)
        self.assertNotEqual(d.session,road.make(10018).session)

class AdvisoryChecks(unittest.TestCase):
    def test_reasons(self):
        self.assertEqual(decision("normal",True,100,.99),"ambiguous")
        self.assertEqual(decision("shared",True,100,.99),"ambiguous")
        self.assertEqual(decision("local",True,19,.99),"sparse")
        self.assertEqual(decision("local",True,20,.80),"answered")
        self.assertEqual(decision("cadence",True,20,.79),"uncertain")
        self.assertEqual(decision("outage",False,100,1.),"missing")
    def test_model_rejects_input(self):
        m=read_model()
        with self.assertRaises(ValueError):
            predict(m,[1.]*78)
        with self.assertRaises(ValueError):
            predict(m,[float("inf")]*79)
        self.assertEqual(infer(m,[],[],"turn",10)["answer"],"unknown")
    def test_scatter_invariance(self):
        a=[[0.,1.],[2.,1.],[1.,1.],[2.,3.]]
        for p in permutations(a):
            self.assertAlmostEqual(min_scatter(p),min_scatter(a))
        self.assertAlmostEqual(min_scatter(a),min_scatter([[x+4.,y-2.] for x,y in a]))
        self.assertEqual(min_scatter([a[0],a[0],a[0],a[1]]),0.)
    def test_partial_votes(self):
        a={m:[1.]*14 for m in SLOTS}
        self.assertFalse(inspect_votes(a,"turn",.6,.1,{"A":False})["checked"])
        with self.assertRaises(ValueError):
            inspect_votes(a,"turn",.6,.1,{m:True for m in SLOTS})
    def test_signed_replay(self):
        ref=json.loads((R/"replay.json").read_bytes())
        self.assertEqual(replay(R),ref)
        self.assertEqual(ref["summary"]["n"],288)
        self.assertEqual(ref["summary"]["receiver"]["unknown"],98)
        self.assertEqual(ref["windows"][31]["outcome"],"received")
        self.assertEqual(ref["windows"][31]["gate"],"QUARANTINE")

class WitnessChecks(unittest.TestCase):
    def setUp(self):
        self.o=(4.,5.)
        self.p={m:(40,(5.+i*.2,6.+i*.15)) for i,m in enumerate(SLOTS)}
        self.z=dict(answer="unknown",reason="ambiguous",forced="normal")
    def test_directions(self):
        self.assertEqual(direction(self.o,self.o,(5.,6.),.4),1)
        self.assertEqual(direction(self.o,self.o,(3.,4.),.4),-1)
        self.assertEqual(direction(self.o,self.o,(5.,4.),.4),0)
        self.assertEqual(direction(self.o,(5.,6.),(5.,6.),.4),0)
    def test_quorum(self):
        a=check(self.o,self.o,self.p,"brake",.15)
        self.assertTrue(a["checked"])
        self.assertEqual(add_evidence(self.z,self.o,self.o,self.p,"brake",.15),"shared")
        self.p["D"]=(41,self.p["D"][1])
        v=check(self.o,self.o,self.p,"brake",.15)
        self.assertTrue(v["quorum"])
        self.assertFalse(v["checked"])
        self.p.pop("C")
        self.assertFalse(check(self.o,self.o,self.p,"brake",.15)["quorum"])
    def test_copies(self):
        a=check(self.o,self.o,{m:self.p["A"] for m in SLOTS},"brake",.15)
        self.assertTrue(a["quorum"])
        self.assertFalse(a["checked"])
        self.assertEqual(a["score"],0.)
    def test_offset_limit(self):
        a=check(self.o,self.o,self.p,"brake",.15)
        shifted={m:(40,(v[0]+1,v[1]+1)) for m,(_,v) in self.p.items()}
        self.assertAlmostEqual(check(self.o,self.o,shifted,"brake",.15)["score"],a["score"])
    def test_preserve_decision(self):
        self.assertEqual(add_evidence(dict(self.z,answer="dual"),self.o,self.o,self.p,"brake",.15),"dual")
        self.assertEqual(add_evidence(self.z,None,self.o,self.p,"brake",.15),"unknown")
        self.assertEqual(add_evidence(dict(self.z,reason="uncertain"),self.o,self.o,self.p,"brake",.15),"unknown")
    def test_bad_delay(self):
        self.p["A"]=(-1,self.o)
        with self.assertRaises(ValueError):
            check(self.o,self.o,self.p,"brake",.15)
if __name__=="__main__":
    unittest.main()
