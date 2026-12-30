"""Run with the pinned dependencies. These tests don't change any release file."""
import json,unittest,itertools,gzip,csv
from traffic import rnd
import packets,policies,sumo_evaluate,sensitivity
from policies import conflict,features,outage
from pathlib import Path
D=Path(__file__).resolve().parent/'results'
class Bounds(unittest.TestCase):
    def test_no_reference(self):
        self.assertFalse(conflict(123,123,None))
    def test_one_sided(self):
        self.assertFalse(conflict(400000,-400000,0))
        self.assertFalse(conflict(800000,200000,0))
    def test_boundary(self):
        self.assertFalse(conflict(320000,320000,0))
        self.assertTrue(conflict(320001,320001,0))
        self.assertTrue(conflict(-320001,-320001,0))
    def test_error_box(self):
        for gap in [0,640001,-640001]:
            for u,v,w in itertools.product((-120000,0,120000),(-120000,0,120000),(-200000,0,200000)):
                self.assertEqual(conflict(u+gap,v+gap,w),gap!=0)
    def test_no_proof_at_equality(self):
        self.assertFalse(conflict(640000-120000,640000-120000,200000))
    def test_unknown_journal(self):
        for v in (None,[],[False,False],[None]*3,[False,True,False],[False,None,False]):
            self.assertFalse(outage(True,v))
        self.assertTrue(outage(True,[False]*3))
        self.assertFalse(outage(False,[False]*3))
    def test_positive_cannot_replace(self):
        for gap,flag in [(True,False),(False,True),(False,False)]:
            self.assertEqual(policies.extend('cadence',gap,flag),'cadence')
        with self.assertRaises(ValueError):policies.extend('unknown',True,True)
class Timing(unittest.TestCase):
    def test_at_cutoff(self):
        series=[(8,840,1,1),(9,1041,1,1),(10,1100,1,1),(11,1100,1,1)]
        self.assertEqual([v.tick for v in features(series,10,40)],[8])
        self.assertEqual([v.tick for v in features(series,10,100)],[8,9,10])
    def test_never_include_future(self):
        self.assertEqual(features([(11,1100,1,1),(10,1101,1,1),(9,-1,0,0)],10,100),())
        self.assertEqual(features([(9,1000,1,1)],60,100),())
    def test_no_reverse(self):
        with self.assertRaises(ValueError):features([(8,790,1,1)],10,100)
    def test_prior_retained(self):
        self.assertEqual(policies.keep('local','dual'),'local')
        self.assertEqual(policies.keep('unknown','dual'),'dual')
    def test_links(self):
        p=[k%3!=1 for k in range(1201)]
        a=packets.timeline(p,100,'clear');b=packets.timeline(p,100,'busy')
        self.assertEqual(b,packets.timeline(p,100,'busy'))
        for x,y,ok in zip(a,b,p):
            self.assertEqual(x.sent,y.sent)
            if ok:self.assertTrue(10<=x.received-x.sample<=44)
            else:self.assertEqual(x.received,y.received)
        self.assertTrue(any(q.received==-1 for q in b))
        self.assertTrue(any(q.received>q.sample+100 for q in b))
    def test_no_future_dependence(self):
        items=[(t,t*100+12,8000000+t*10,t) for t in range(70)]
        m=policies.model()
        self.assertEqual(policies.core(m,items,items,50),policies.core(m,items[:51],items[:51],50))
class Results(unittest.TestCase):
    def test_hashes(self):
        sumo_evaluate.verify()
        self.assertEqual(len(policies.model()['features']),79)
    def test_paired_outputs(self):
        x=json.loads((D/'results.json').read_text())
        self.assertEqual(len(x['groups']),4)
        for k,d in x['groups'].items():
            v=d['methods']
            self.assertEqual(v['source_log']['change']['added'],1800)
            self.assertEqual(v['combined']['change']['wrong'],0)
            self.assertEqual(v['review']['answers'],v['same_source']['answers'])
            self.assertEqual(v['combined']['classes']['normal']['answers'],0)
            if k.endswith('clear'):self.assertEqual(d['comparison']['different'],0)
    def test_switch(self):
        x=sensitivity.compute(D)
        self.assertEqual(x,json.loads((D.parent/'mixture.json').read_text()))
        for prof,res in x.items():
            p=res['crossover'];a=res['good'];b=res['wrong']
            self.assertAlmostEqual(p*b/((1-p)*a+p*b),.01)
            self.assertEqual(res['grid'][0]['risk'],0.)
            self.assertEqual(res['grid'][-1]['risk'],1.)
    def test_proof_assumptions(self):
        z=json.loads((D/'stops/results.json').read_text())
        self.assertGreater(z['motion']['signals']['slow'],0)
        for u in z['groups'].values():
            self.assertEqual(u['normal_pairs']['flagged_at_separation'],u['normal_pairs']['separated'])
if __name__=='__main__':unittest.main()
