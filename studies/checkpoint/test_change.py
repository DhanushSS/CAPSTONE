"""Tests of the one-change proof including empty and degenerate segments."""
import random
import unittest
from checkpoint import Packet,Contract,U,S,E,prepare
from one_change import alternatives,review,classify
from test_checkpoint import packets,FULL
from kinematics import separate


class TestChange(unittest.TestCase):
    def test_requires_opt_in(self):
        q=packets()
        self.assertEqual(review(U,0,0,q,20,contract=FULL),U)
        self.assertEqual(review(U,0,0,q,20,at_most_one_change=True),U)
        self.assertEqual(review(U,0,0,q,20,contract=FULL,at_most_one_change=True),S)
        self.assertEqual(review('normal',0,0,q,20,contract=FULL,at_most_one_change=True),'normal')
        with self.assertRaises(ValueError):
            alternatives(q,23)

    def test_missing_side_is_inconclusive(self):
        q=packets()[25:]
        self.assertEqual(alternatives(q,10),(prepare(q,'bounded')[10],))
        self.assertEqual(alternatives([],20),())
        self.assertEqual(classify(U,0,0,()),U)

    def test_disjoint_choices_are_preserved(self):
        from checkpoint import Evidence
        a=Evidence(10000000,11000000,0,0,'ok',1)
        b=Evidence(14000000,15000000,0,0,'ok',1)
        self.assertEqual(classify(U,12500000,12500000,(a,b)),S)
        self.assertEqual(classify(U,14900000,14900000,(a,b)),U)

    def test_all_49_breaks_and_five_checkpoints(self):
        q=packets()
        for cut in range(1,50):
            rows=[p._replace(speed=p.speed+(1000000 if p.slot<=cut else -1000000)) for p in q]
            for k in (10,20,30,40,50):
                parts=alternatives(rows,k)
                self.assertTrue(any(e.low<=21000000<=e.high for e in parts))
                self.assertEqual(classify(U,21000000,21000000,parts),U)
                self.assertEqual(classify(U,18000000,18000000,parts),S)

    def test_missing_packet_on_boundary(self):
        rows=[p._replace(speed=p.speed+(750000 if p.slot<20 else -250000)) for p in packets() if p.slot!=20]
        support=alternatives(rows,20)
        self.assertTrue(any(e.low<=21000000<=e.high for e in support))
        self.assertEqual(classify(U,21000000,21000000,support),U)

    def test_arbitrary_noisy_switch(self):
        r=random.Random(73014)
        trace,positions=separate(600044)
        for i in range(250):
            start=r.randrange(1100)
            a,b=[r.randint(-1000000,1000000) for _ in range(2)]
            cut=r.randint(1,49)
            q=[]
            for slot in range(1,51):
                if r.random()<.3:
                    continue
                j=slot-r.randint(0,min(slot,3))
                x=positions[start+j][0]+r.randint(-E,E)
                v=round(trace[start+j][1]*1000000)+(a if slot<=cut else b)+r.randint(-200000,200000)
                q.append(Packet(slot,j,x,r.randint(-E,E),v))
            k=r.choice((10,20,30,40,50))
            v=round(trace[start+k][1]*1000000)
            support=alternatives(q,k)
            self.assertTrue(any(z.low<=v<=z.high for z in support))
            self.assertEqual(classify(U,v-120000,v+120000,support),U)


if __name__=='__main__':
    unittest.main()
