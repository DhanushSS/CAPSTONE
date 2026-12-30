"""Boundary checks and independent, randomized controls. Run with python -m unittest."""
import random
import unittest

import calibration as c
import evidence as e


def point(k):
    return e.Support(k,k,"speed")


def series(n=100, speed=10_000_000):
    return [(speed, 100*i+30) for i in range(1,n+1)]


class InputTests(unittest.TestCase):
    def test_deadline(self):
        samples = [(3,200),(4,301),(5,-1),(None,420)]
        self.assertEqual(e.received(samples,100),(None,3,None,None,None))
        self.assertEqual(e.received(samples,1100),(None,3,4,None,None))

    def test_invalid_time(self):
        with self.assertRaises(ValueError):
            e.received([(2,99)],100)
        with self.assertRaises(ValueError):
            e.received([(2,101)],500)

    def test_unknown_or_duplicate_stamp(self):
        p = e.Reference(5,3,0,0)
        for entries in ([p,p],[p._replace(stamp=1)],[p._replace(stamp=None)]):
            with self.assertRaises(ValueError):
                e.reference_bounds(entries,20)

    def test_lane_and_time(self):
        p = e.Reference(7,4,e.LANE,2_000_000)
        lo,hi = e.reference_bounds([p],9)
        self.assertEqual((lo[4],hi[4]),(800000,3200000))
        self.assertEqual(hi[1],3200000+3*450001)
        self.assertIsNone(hi[8])
        self.assertIsNone(e.reference_bounds([p._replace(lateral=e.LANE+1)],9)[1][4])

    def test_speed_edge_and_missing(self):
        a = (None,2_000_000)
        b = e.reference_bounds([e.Reference(1,1,0,3_320_000)],1)
        self.assertFalse(e.speed_support(a,a,b))
        b = e.reference_bounds([e.Reference(1,1,0,3_320_001)],1)
        self.assertEqual(e.speed_support(a,a,b),(point(1),))
        self.assertFalse(e.speed_support(a,(None,None),b))
        self.assertFalse(e.speed_support(a,(None,2_240_001),b))

    def test_incoherent_ref_abstains(self):
        a = (None,1_000_000,1_000_000)
        b = e.reference_bounds([e.Reference(1,1,0,4_000_000),e.Reference(2,1,0,7_000_000)],2)
        self.assertEqual(e.speed_support(a,a,b),())

    def test_distance_boundary(self):
        v = [None]+[10_000_000]*10
        self.assertEqual(e.distance_support(v,{10:10_440_000}),())
        self.assertEqual(e.distance_support(v,{10:10_440_001}),(e.Support(1,10,"distance"),))
        v[1] = None
        self.assertEqual(e.distance_support(v,{10:12_000_000}),())

    def test_malformed_distance(self):
        for d in ({0:100},{10:-200001},{20:1.0},{15:100}):
            with self.assertRaises(ValueError):
                e.distance_support([None]+[10]*20,d)


class BracketTests(unittest.TestCase):
    def test_unsupported_default(self):
        self.assertEqual(e.inspect(e.UNKNOWN,50,[],[],[],{}).label,e.UNKNOWN)
        self.assertEqual(e.inspect("outage",50,[],[],[],{}).label,"outage")

    def test_threshold(self):
        table = e.Index([point(20),point(70)])
        self.assertTrue(table.check(50,50))
        self.assertFalse(table.check(50,49))
        self.assertFalse(table.check(50,0))
        self.assertTrue(table.check(70,0))

    def test_no_radius_extension(self):
        self.assertFalse(e.Index([point(19),point(51)]).check(50,99))
        self.assertFalse(e.Index([point(49),point(81)]).check(50,99))

    def test_future_wait(self):
        t = e.Index([point(49),point(80)],True)
        self.assertEqual(t.review(e.UNKNOWN,50,50).wait_ms,4000)
        self.assertEqual(t.review("normal",50,50).wait_ms,0)
        self.assertEqual(t.review("normal",50,50).label,"normal")

    def test_interval_cannot_certify_interior(self):
        only = e.Index([e.Support(41,50,"distance")])
        for k in (41,45,50):
            self.assertFalse(only.check(k,50))

    def test_two_opposite_distances(self):
        t = e.Index([e.Support(41,50,"distance"),e.Support(51,60,"distance")])
        self.assertTrue(t.check(50,19))
        self.assertFalse(t.check(50,18))

    def test_no_self_confirmation(self):
        self.assertEqual(e.Index([]).check(30,50),())
        self.assertEqual(e.Index([point(29)]).check(30,50),())

    def test_literal_enumeration(self):
        r = random.Random(98431)
        for _ in range(70):
            evs = [point(r.randint(1,130)) for i in range(r.randint(0,35))]
            evs.extend(e.Support(k-9,k,"distance") for k in range(10,131,10) if r.random()<.4)
            r.shuffle(evs)
            idx = e.Index(evs)
            for t in range(10,131,10):
                for gap in (0,10,20,49,50,60):
                    expected = any(t-30<=a.start<=a.end<=t<=b.start<=b.end<=t+30 and
                                   b.end-a.start<=gap for a in evs for b in evs)
                    self.assertEqual(bool(idx.check(t,gap)),expected)

    def test_api_disables_interpolation_by_default(self):
        stream = series()
        refs = [e.Reference(k,k,0,14_000_000) for k in (42,58)]
        opts = e.Assumptions(True,True,True)
        res = e.inspect(e.UNKNOWN,50,stream,stream,refs,{},contract=opts)
        self.assertEqual(res.label,e.UNKNOWN)
        yes = e.Assumptions(True,True,True,False,50)
        res = e.inspect(e.UNKNOWN,50,stream,stream,refs,{},contract=yes)
        self.assertEqual(res.label,e.SHARED)
        self.assertEqual(res.reason,"bracket")


class CalibrationTests(unittest.TestCase):
    def test_too_few(self):
        self.assertEqual(c.fit([],24).status,"too_few")
        with self.assertRaises(ValueError):
            c.fit([],121)

    def test_equality_kept(self):
        self.assertFalse(c.fit([(10,1,3),(20,3,5)],0).intervals)

    def test_contradictory_records(self):
        self.assertEqual(c.fit([(10,-3,-1),(20,0,3)],0).status,"inconsistent")
        self.assertEqual(c.fit([(10,0,1),(20,5,6),(30,10,11)],1).status,"over_budget")

    def test_random_constant_offset_kept(self):
        r = random.Random(124)
        for num in range(25):
            truth = r.randint(-12500000,12500000)
            obs = []
            for i in range(1,121):
                residual = truth+r.randint(-c.HALF,c.HALF)
                if i<=num:
                    residual += r.choice([-1,1])*15_000_000
                obs.append((10*i,residual-c.HALF,residual+c.HALF))
            fit = c.fit(obs,24)
            self.assertEqual(fit.status,"ok")
            self.assertTrue(fit.low<=truth<=fit.high)
            self.assertTrue(all(q.end<=10*num for q in fit.intervals))

    def test_offset_and_burst(self):
        v = [None]+[10_000_000]*1200
        all_bias = {t:11_000_000 for t in range(10,1201,10)}
        self.assertEqual(c.fit(c.residuals(v,all_bias),24).intervals,())
        burst = {t:10_000_000+1_000_000*int(560<=t<=650) for t in all_bias}
        m = c.fit(c.residuals(v,burst),24)
        self.assertTrue(e.Index(m.intervals).check(600,50))

    def test_full_record_api(self):
        channel = series(1200)
        travel = {t:11_000_000 for t in range(10,1201,10)}
        contract = e.Assumptions(True,False,False,False,50)
        opts = dict(contract=contract,constant_bias=True,budget=24)
        result = c.inspect_record(e.UNKNOWN,10,channel,[],[],travel,**opts)
        self.assertEqual((result.label,result.wait_ms),(e.UNKNOWN,119000))
        self.assertEqual(c.inspect_record("normal",10,channel,[],[],travel,**opts).wait_ms,0)

    def test_short_record_rejected(self):
        with self.assertRaises(ValueError):
            list(c.residuals([None]+[1]*120,{}))

    def test_conflicting_contracts(self):
        with self.assertRaises(ValueError):
            c.inspect_record(e.UNKNOWN,10,[],[],[],{},
                contract=e.Assumptions(True,False,False,True,50),constant_bias=True,budget=24)


if __name__=="__main__":
    unittest.main()
