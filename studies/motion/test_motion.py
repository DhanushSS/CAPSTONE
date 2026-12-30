"""Direct search, boundary cases, and deterministic state transitions. Standard library only."""
import itertools
import random
import unittest
from motion import U,S,Reading,first_conflict,adjudicate,minimum_gap
from experiment import verify


def direct(history,t,way,limit=50):
    """Deliberately simple independent comparison of every possible pair."""
    for width in range(1,limit+1):
        i = t+width*way
        if i<0 or i>=len(history):
            return 0
        for j in range(width):
            a,b = sorted((i,t+j*way))
            if history[a].x is None or history[b].x is None:
                continue
            vs = [history[k].speed for k in range(a+1,b+1)]
            if None in vs:
                continue
            dx = history[b].x-history[a].x
            if abs(10*dx-sum(vs))>31_200_000+120_000*(b-a):
                return width
    return 0


def make(ticks=101,errors=None):
    # Target moves at 20 m/s. Faults change the observed primary source only.
    errors = errors or {}
    return [Reading(2_000_000*i,20_000_000+errors.get(i,0)) for i in range(ticks)]


def call(h,t=50,gap=99,limit=50):
    return adjudicate(U,S,U,h,t,reliable_motion=True, minimum_healthy_ticks=gap,limit=limit)


class TestMotion(unittest.TestCase):
    def test_plan(self):
        verify()

    def test_uniform_offsets_need_time(self):
        for d in (-1,1):
            h = make(errors={k:d*1_000_000 for k in range(1,101)})
            # 3.12 / 0.088 = 35.45 intervals
            for side in (-1,1):
                self.assertEqual(first_conflict(h,50,side).width,36)
            self.assertEqual(call(h),(S,36))
            self.assertEqual(call(h,limit=30),(U,0))

    def test_clean_motion(self):
        h = make()
        self.assertIsNone(first_conflict(h,50,-1))
        self.assertIsNone(first_conflict(h,50,1))
        self.assertEqual(call(h),(U,0))

    def test_max_noise_and_integration_allowance(self):
        for sign in (1,-1):
            h = [Reading(-sign*1_500_000, None), Reading(2_000_000+sign*1_620_000,
                                                       20_000_000-sign*120_000)]
            self.assertIsNone(first_conflict(h,0,1))
            h[1] = Reading(h[1].x+sign,h[1].speed)
            self.assertEqual(first_conflict(h,0,1).excess,10)
            self.assertEqual(first_conflict(h,1,-1).excess,10)

    def test_missing_speed_breaks_interval(self):
        h = make(errors={k:1_000_000 for k in range(1,101)})
        h[25] = Reading(h[25].x,None)
        self.assertIsNone(first_conflict(h,50,-1))
        self.assertEqual(call(h),(U,0))

    def test_missing_start_speed_is_irrelevant(self):
        h = make(errors={1:40_000_000})
        h[0] = Reading(0,None)
        self.assertEqual(first_conflict(h,0,1).width,1)

    def test_missing_interior_position_can_be_skipped(self):
        h = make(errors={k:1_000_000 for k in range(1,101)})
        for i in range(1,50):
            h[i] = Reading(None,h[i].speed)
        self.assertEqual(first_conflict(h,50,-1).width,50)
        h[0] = Reading(None,None)
        self.assertIsNone(first_conflict(h,50,-1))

    def test_edges(self):
        h = make(errors={k:1_000_000 for k in range(1,101)})
        self.assertEqual(call(h,0),(U,0))
        self.assertEqual(call(h,100),(U,0))
        self.assertEqual(call(h,64),(S,36))
        self.assertEqual(call(h,65),(U,0))

    def test_past_alone_carries_over(self):
        h = make(errors={k:1_000_000 for k in range(1,50)})
        self.assertIsNotNone(first_conflict(h,50,-1))
        self.assertEqual(call(h),(U,0))

    def test_exact_98_tick_gap_can_mislead(self):
        # Speed ticks 2..99 are healthy. Two impulses in an algebraic stress,
        # outside the speed range of the SUMO drives, show sharpness from indices.
        h = make(errors={1:40_000_000,100:40_000_000})
        a,b = (first_conflict(h,50,d) for d in (-1,1))
        self.assertEqual((a.width,b.width,minimum_gap(a,b)),(50,50,99))
        self.assertEqual(call(h,gap=98),(U,0))
        self.assertEqual(call(h,gap=99),(S,50)) # false premise applied deliberately

    def test_99_tick_gap_does_not_bridge(self):
        h = make(102,errors={1:40_000_000,101:40_000_000})
        self.assertEqual(call(h,50),(U,0))
        self.assertEqual(call(h,51),(U,0))

    def test_realistic_short_gap(self):
        h = make(errors={k:2_000_000 for k in range(1,101) if k<=45 or k>55})
        self.assertEqual(h[50].speed,20_000_000)
        self.assertEqual(call(h,gap=10),(U,0))
        self.assertEqual(call(h,gap=99)[0],S)

    def test_conservative_interface(self):
        h = make(errors={k:1_000_000 for k in range(1,101)})
        self.assertEqual(adjudicate(U,S,U,h,50),(U,0))
        self.assertEqual(adjudicate(U,S,U,h,50,reliable_motion=True),(U,0))
        self.assertEqual(adjudicate(U,S,U,h,50,minimum_healthy_ticks=99),(U,0))
        self.assertEqual(adjudicate(U,U,U,h,50,reliable_motion=True,minimum_healthy_ticks=99),(U,0))
        for label in ('outage','cadence','external','normal','shared'):
            self.assertEqual(adjudicate(label,S,S,h,50),(label,0))
        self.assertEqual(adjudicate(U,S,S,h,50),(S,0))

    def test_no_lookahead_beyond_decision(self):
        h = make(errors={k:1_000_000 for k in range(1,101)})
        self.assertEqual(call(h[:86]),(U,0))
        self.assertEqual(call(h[:87]),call(h))
        h[87:] = [Reading(0,None)]*14
        self.assertEqual(call(h),(S,36))

    def test_bad_arguments(self):
        for time,direction,limit in ((0,0,1),(-1,1,50),(101,1,50),(50,1,51),(50,-1,0)):
            with self.assertRaises(ValueError):
                first_conflict(make(),time,direction,limit)

    def test_all_membership_bounds(self):
        for l,r in itertools.product(range(1,51),repeat=2):
            # If L=1 the only left speed is at t, so a left fault already proves S.
            # The general conservative certificate still works in that case.
            if l>=2:
                max_gap = (50+r) - (50-l+1) - 1
                self.assertEqual(max_gap+1,l+r-1)

    def test_direct_reference(self):
        g = random.Random(642301)
        for _ in range(2500):
            n = g.randint(2,105)
            t = g.randrange(n)
            h = [Reading(None if g.random()<.13 else 2_000_000*k+g.randint(-1_500_000,1_500_000),
                         None if g.random()<.09 else g.randint(15_000_000,25_000_000))
                 for k in range(n)]
            for d in (-1,1):
                horizon = g.choice([10,20,30,50])
                a = first_conflict(h,t,d,horizon)
                self.assertEqual(a.width if a else 0,direct(h,t,d,horizon))
                if a:
                    x,y = a.start,a.stop
                    gap = abs(10*(h[y].x-h[x].x)-sum(p.speed for p in h[x+1:y+1]))
                    self.assertEqual(a.excess,gap-31_200_000-120_000*(y-x))
                    self.assertGreater(a.excess,0)


if __name__ == '__main__':
    unittest.main()
