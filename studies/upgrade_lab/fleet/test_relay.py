"""Independent checks compare the streaming computation to all eligible pairs."""
import itertools
import unittest
import numpy as np
from relay import relay, NS, WINDOW

def oracle(meta,p,threshold,delay_ms):
    answer={k:np.zeros(len(p)) for k in ('carry','naive','distinct','combined')}
    for i,(now,stamp,alias,rx) in enumerate(meta):
        votes=[]
        for j,(then,sent,a,r) in enumerate(meta):
            if not (p[j]>=threshold and a==alias and sent<stamp and 0<now-then<=WINDOW):
                continue
            if r==rx:
                answer['carry'][i]=max(answer['carry'][i],p[j])
            elif now-then>=delay_ms*1000000:
                votes.append((sent,r,p[j]))
        for (at,x,s),(bt,y,t) in itertools.combinations(votes,2):
            if x!=y:
                answer['naive'][i]=max(answer['naive'][i],min(s,t))
                if at!=bt:
                    answer['distinct'][i]=max(answer['distinct'][i],min(s,t))
        answer['combined'][i]=max(answer['distinct'][i],answer['carry'][i])
    return answer

class TestRelay(unittest.TestCase):
    def test_random_against_oracle(self):
        rng=np.random.default_rng(55372)
        for delay in (200,1000):
            for _ in range(24):
                meta=[]
                for i in range(70):
                    sent=int(rng.integers(0,90))*100000000
                    meta.append((sent+int(rng.integers(0,8))*50000000,sent,
                                 int(rng.integers(0,3)),int(rng.integers(0,6))))
                p=rng.choice([.2,.5,.9,1.],len(meta))
                got=relay(meta,p,.5,delay)
                want=oracle(meta,p,.5,delay)
                for key in want:
                    np.testing.assert_array_equal(got[key],want[key])
    def test_shared_broadcast(self):
        r=relay([(0,0,3,0),(0,0,3,1),(NS,NS,3,2)],[1,1,.1],.7,200)
        self.assertEqual(r['naive'][2],1)
        self.assertEqual(r['distinct'][2],0)
    def test_exclude_self(self):
        r=relay([(0,0,3,2),(NS,NS,3,1),(2*NS,2*NS,3,2)],[1,1,.1],.7,200)
        self.assertEqual(r['naive'][2],0)
        self.assertEqual(r['carry'][2],1)
    def test_order_and_expiry(self):
        r=relay([(0,0,3,0),(NS,NS,3,1),(NS+1,NS+1,3,2),(7*NS,7*NS,3,2)],[1,1,.1,.1],.7,200)
        self.assertFalse(r['distinct'].any())
    def test_no_relay_feedback(self):
        r=relay([(0,0,3,0),(NS,NS,3,1),(2*NS,2*NS,3,2),(3*NS,3*NS,3,3),
                 (6*NS+1,6*NS+1,3,4)],[1,1,.1,.1,.1],.7,200)
        np.testing.assert_array_equal(r['distinct'],[0,0,1,1,0])
    def test_alias_separation(self):
        r=relay([(0,0,3,0),(NS,NS,4,1),(2*NS,2*NS,3,2)],[1,1,.1],.7,200)
        self.assertEqual(r['distinct'][2],0)

if __name__=='__main__':
    unittest.main()
