"""Synthetic edge cases and independent property checks for the speed projections."""
import unittest,random
import numpy as np
from drift import (AMP,INF,PAIR,Support,auxiliary,flags,primary,project,references)
from proofs import graph,shortest
from reset import union_models,decide


def flat(x=12000000,n=2):
    return [[(s,s,x) for s in range(1,51)] for _ in range(n)]


class Bounds(unittest.TestCase):
    def test_noise_and_offset(self):
        ref=references([flat()])
        self.assertTrue(ref.ok.all())
        self.assertEqual((ref.low.min(),ref.high.max()),(10800000,13200000))

    def test_empty_reference(self):
        ref=references([[[]]])
        self.assertFalse(ref.ok.any())
        self.assertFalse(project(ref,auxiliary([[0]*5])).ok.any())

    def test_order(self):
        r=flat()
        a=references([r]);b=references([[list(reversed(block)) for block in r]])
        np.testing.assert_equal(a.low,b.low)
        np.testing.assert_equal(a.high,b.high)

    def test_timestamp_errors(self):
        for invalid in [[(1,-3,0)],[(1,2,0)],[(2,1,0),(2,2,0)],[(51,50,0)],[(5,4,.5)]]:
            with self.assertRaises(ValueError):references([[invalid]])

    def test_no_negatives(self):
        b=references([flat(0)])
        self.assertEqual(b.low.min(),0)

    def test_inconsistent_duplicate_tick(self):
        self.assertFalse(references([[[(1,1,1000000),(2,1,5000000)]]]).ok.any())

    def test_missing_auxiliary(self):
        b=references([flat()])
        m=project(b,auxiliary([[None]*10]))
        np.testing.assert_equal(b.low,m.low)
        np.testing.assert_equal(b.high,m.high)

    def test_reject_invalid_model(self):
        b=references([flat()])
        for rate in (-1,2100000,0.2):
            with self.assertRaises(ValueError):project(b,auxiliary([[0]*10]),rate)
        with self.assertRaises(ValueError):project(b,auxiliary([[1]*5]))

    def test_empty_and_touch(self):
        x=np.array([[True]])
        p=primary([[(1000000,1000000,400)]],400)
        r=Support(p.high,p.high+1,x)
        self.assertFalse(flags(p,r,x).any())
        self.assertTrue(flags(p,Support(p.high+1,p.high+2,x),x).all())
        self.assertFalse(flags(p,Support(p.high+1,p.high+2,~x),x).any())

    def test_cutoff_and_mismatch(self):
        p=primary([[(0,0,400),(0,0,401),(0,0,-1),(None,0,0),(0,None,0),(0,2*PAIR+1,1)]],400)
        self.assertEqual(p.ok.tolist(),[[True,False,False,False,False,False]])

    def test_rate_can_resolve(self):
        ref=references([flat()])
        obs=auxiliary([[10800000]+[12000000]*9])
        broad=project(ref,obs,2*AMP)
        exact=project(ref,obs)
        self.assertTrue(exact.ok.all())
        # The low first reading limits positive bias and raises the next lower bound.
        self.assertEqual(exact.low[0,1],11550000)
        self.assertGreater(exact.low[0,1],broad.low[0,1])

    def test_exact_reset_matches_individual_graphs(self):
        rng=random.Random(7117)
        for _ in range(7):
            packets=flat()
            for j,r in enumerate(packets):
                packets[j]=[(i,t,v+rng.randint(-1000000,1000000)) for i,t,v in r]
            a=auxiliary([[12000000+(200000 if j<4 else -200000) for j in range(10)]])
            m=union_models(references([packets]),a)
            n,edges=graph(packets,a[0])
            for cut in range(1,10):
                k=103+cut
                e=[(u,v,2000000 if {u,v}=={k,k+1} else w) for u,v,w in edges]
                try:
                    lo,_=shortest(n,e,True);hi,_=shortest(n,e)
                except ValueError:
                    self.assertFalse(m.ok[0,0,cut-1])
                    continue
                self.assertTrue(m.ok[0,0,cut-1])
                np.testing.assert_equal(m.low[0,:,cut-1],lo[13:104:10])
                np.testing.assert_equal(m.high[0,:,cut-1],hi[13:104:10])

    def test_all_reset_candidates_infeasible(self):
        b=references([flat()])
        m=union_models(b,auxiliary([[23000000]*10]))
        primary_pair=primary([[(50000000,50000000,1)]*10],400)
        out,ok=decide(m,primary_pair,np.ones((1,10),dtype=bool))
        self.assertFalse(ok.any())
        self.assertFalse(out.any())

    def test_fast_drift_can_be_inconsistent(self):
        r=flat()
        p=[[(k,t,x+(-1000000 if j==0 else 1000000)) for k,t,x in group] for j,group in enumerate(r)]
        a=auxiliary([[13000000]*5+[11000000]*5])
        b=references([p])
        self.assertFalse(project(b,a).ok.any())
        ok=union_models(b,a).ok.ravel()
        self.assertEqual(np.flatnonzero(ok).tolist(),[4])


if __name__=='__main__':unittest.main()
