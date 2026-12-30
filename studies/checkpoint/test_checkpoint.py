"""Public interface, adversarial boundary cases and direct cross-checks."""
import random
import unittest
from checkpoint import Packet,Contract,Evidence,prepare,decide,review,E,U,S,BIAS
from audit import direct
from followup import grid

FULL=Contract(True,True,True,True,True)
BOUNDED=FULL._replace(fixed_offset=False)


def packets(speed=21000000,bias=0):
    return [Packet(i,i,speed*i//10+(-E if i==1 else E if i==50 else 0),0,speed+bias)
            for i in range(1,51)]


def worlds():
    # Both worlds produce identical visible records. In A the target travels
    # at 21 m/s while both speeds come from the 20 m/s neighbour. In B the
    # target travels at 20 m/s. Both recorded positions drift by 1 m/s,
    # and the reference speed has a constant +1 m/s offset.
    def build(v,drift,offset):
        trace={}
        rows=[]
        for i in range(1,51):
            x=v*i//10+drift*i//10
            err=-E if i==1 else E if i==50 else 0
            rows.append(Packet(i,i,x+err,0,v+offset))
            trace[i]=(x,0)
        return 20000000,20000000,rows,trace
    return build(21000000,0,0),build(20000000,1000000,1000000)


class TestRules(unittest.TestCase):
    def test_prior_preserved(self):
        for label in ('outage','shared','local','external','normal','cadence','dual'):
            self.assertEqual(review(label,1,1,packets(),50,contract=FULL),label)

    def test_no_assumptions(self):
        self.assertEqual(review(U,10000000,10000000,packets(),50),U)
        for field in ('bounded_measurements','simulated_sources','lane_and_pair'):
            self.assertEqual(review(U,10000000,10000000,packets(),50,
                                    contract=FULL._replace(**{field:False})),U)

    def test_unavailable(self):
        for a,b in [(None,0),(0,None),(None,None)]:
            self.assertEqual(review(U,a,b,packets(),50,contract=FULL),U)
        self.assertEqual(review(U,0,0,[],50,contract=FULL),U)
        self.assertEqual(review(U,0,0,[p._replace(y=E+1) for p in packets()],50,contract=FULL),U)

    def test_age(self):
        for ts in (None,0,51):
            self.assertEqual(prepare([Packet(50,ts,1,0,0)])[50].state,'missing_time')
        q=[p._replace(stamp=None) for p in packets()]
        self.assertEqual(review(U,0,0,q,50,contract=FULL),U)
        self.assertEqual(review(U,0,0,q,50,contract=FULL._replace(clocks=False)),S)
        self.assertEqual(review(U,0,0,q,50,contract=FULL._replace(clocks=False),track={}),U)

    def test_filter_geometry(self):
        q=packets()
        q[0]=q[0]._replace(y=E)
        q[1]=q[1]._replace(y=-E)
        q[2]=q[2]._replace(y=E+1,speed=58000000)
        self.assertEqual(prepare(q)[50].used,49)
        self.assertEqual(prepare(q)[50].state,'ok')

    def test_bad_packets(self):
        for bad in (Packet(0,0,0,0,0),Packet(1,1,None,0,0),Packet(3,3,0,0,True)):
            self.assertEqual(prepare([bad])[50].state,'bad_packet')
        self.assertEqual(prepare(packets()*2)[10].state,'bad_packet')
        with self.assertRaises(ValueError):
            review(U,1,1,[],51,contract=FULL)
        with self.assertRaises(ValueError):
            prepare([],'arbitrary')

    def test_duplicate_acquisition(self):
        p=Packet(1,1,-E,0,10000000)
        self.assertEqual(prepare([p,p._replace(slot=2,x=E)])[20].state,'ok')
        self.assertEqual(prepare([p,p._replace(slot=2,x=E+1)])[20].state,'bad_position')

    def test_strict_intersection(self):
        e=Evidence(12000000,14000000,-BIAS,BIAS,'ok',10)
        for speed,val in [(11880000,U),(11879999,S),(14120000,U),(14120001,S)]:
            self.assertEqual(decide(U,speed,speed,e),val)
        self.assertEqual(decide(U,10000000,10240001,e),U)
        self.assertEqual(decide(U,10000000,None,e,allow_missing_radio=True),S)
        self.assertEqual(decide(U,10000000,10240000,e),S)

    def test_track_veto(self):
        q=packets()
        for gap,expected in [(3000000,S),(3000001,U)]:
            tr={1:(q[0].x+gap,0)}
            self.assertEqual(review(U,0,0,q,50,contract=FULL,track=tr),expected)

    def test_bad_block(self):
        q=packets()
        q[32]=q[32]._replace(speed=19000000)
        self.assertEqual(prepare(q)[50].state,'bad_speed')
        self.assertEqual(review(U,0,0,q,50,contract=FULL),U)
        q=packets()
        q[-1]=q[-1]._replace(x=q[-1].x+16000000)
        self.assertEqual(prepare(q)[50].state,'bad_position')

    def test_baseline_bounds(self):
        for b in (-1000000,-231501,0,766567,1000000):
            q=packets(21000000,b)
            for mode in ('block','bounded','untimed'):
                for e in prepare(q,mode)[10::10]:
                    self.assertTrue(e.low<=21000000<=e.high)
                    self.assertTrue(e.bias_min<=b<=e.bias_max)
            self.assertEqual(review(U,21000000,21000000,q,50,contract=FULL),U)
            self.assertEqual(review(U,10000000,10000000,q,50,contract=FULL),S)

    def test_prefix_disallows_future(self):
        q=packets()
        q[-1]=q[-1]._replace(speed=41000000)
        self.assertEqual(review(U,3000000,3000000,q,10,contract=FULL),U)
        self.assertEqual(review(U,3000000,3000000,q,10,contract=FULL,prefix=True),S)

    def test_identical_worlds(self):
        a,b=worlds()
        self.assertEqual(a,b)
        local,radio,q,track=a
        self.assertEqual(review(U,local,radio,q,50,contract=FULL,track=track),S)
        self.assertEqual(review(U,local,radio,q,50,contract=BOUNDED,track=track),U)

    def test_grid_excludes_a_valid_offset(self):
        e=Evidence(12000000,14000000,200000,800000,'ok',45)
        self.assertEqual(grid(e).state,'no_grid')

    def test_stopped(self):
        for b in (-BIAS,BIAS):
            q=packets(0,b)
            self.assertEqual(review(U,-120000,120000,q,50,contract=FULL),U)
            self.assertEqual(prepare(q)[50].low,0)

    def test_random_physical_samples(self):
        r=random.Random(7501)
        for _ in range(500):
            v=[r.randint(0,2400000)*10]
            x=[r.randint(0,100000)]
            for k in range(50):
                v.append(max(0,v[-1]+r.randint(-45000,25000)*10))
                x.append(x[-1]+v[-1]//10)
            b=r.randint(-BIAS,BIAS)
            rows=[]
            for k in range(1,51):
                if r.random()<.20:
                    continue
                j=k-r.randint(0,min(3,k))
                rows.append(Packet(k,j,x[j]+r.randint(-E,E),r.randint(-E,E),v[j]+b+r.randint(-200000,200000)))
            t=r.choice(range(10,51,10))
            lit=direct([(p.stamp,p.x,p.speed) for p in rows],[t])[t]
            e=prepare(rows)[t]
            self.assertEqual(e[:4],lit)
            self.assertTrue(e.low<=v[t]<=e.high and e.bias_min<=b<=e.bias_max)
            inputs=[v[t]+r.randint(-120000,120000) for _ in range(2)]
            self.assertEqual(review(U,*inputs,rows,t,contract=FULL),U)

if __name__=='__main__':
    unittest.main()
