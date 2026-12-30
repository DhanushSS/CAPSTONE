"""Test the constructive counterexample independently of the simulated benchmark labels."""
import random
import unittest
from test_guard import sample, Z
from witness import tighten, construct, find_world
from ambiguity import validate


def straight(bias=-1_000_000):
    rows = sample(0)
    for i,p in enumerate(rows):
        p.update(track_x=40_000_000+i*2_000_000, packet_x=40_000_000+(i-i%2)*2_000_000,
                 reference=Z+bias)
    return rows


class WitnessChecks(unittest.TestCase):
    def test_discrete_bias(self):
        rows = straight()
        w = find_world(rows)
        validate(rows,w)
        self.assertEqual(w['bias'],-1_000_000)

    def test_general_bias(self):
        rows = straight(500_000)
        for b in (-1_000_000,0,1_000_000):
            self.assertIsNone(construct(rows,b))
        w = find_world(rows)
        validate(rows,w)
        self.assertTrue(0<w['bias']<1_000_000)

    def test_speed_infeasible(self):
        self.assertIsNone(find_world(straight(1_320_001)))
        rows = straight(1_320_000)
        validate(rows,find_world(rows))

    def test_position_infeasible(self):
        rows = straight()
        rows[4]['track_x'] += 4_000_000
        self.assertIsNone(find_world(rows))

    def test_timestamp_unavailable(self):
        rows = straight()
        rows[1].update(track_x=None,track_y=None,local=None)
        rows[2].update(reference=None,packet_x=None,packet_y=None)
        w = find_world(rows)
        validate(rows,w)
        self.assertIsNone(w['lags'][2])

    def test_y_outside(self):
        rows = straight()
        rows[0]['packet_y'] = 3_000_001
        self.assertIsNone(find_world(rows))

    def test_substitution_rejects_tampering(self):
        rows = straight()
        w = find_world(rows)
        for change in [dict(x0_tenths=0),dict(bias=1_000_001),dict(y=1_500_001),
                       dict(speed=0),dict(lags=[2]*8)]:
            with self.assertRaises(AssertionError):
                validate(rows,dict(w,**change))

    def test_integer_bounds_against_brute_force(self):
        g = random.Random(4)
        for _ in range(4000):
            s,t = g.randrange(-1,8),g.randrange(-1,8)
            x = 10_000_000
            z = x - 2_000_000*(t-s) + g.choice([-1,1])*3_000_000+g.randint(-5,5)
            actual = tighten([(s,z)],t,x,Z-12,Z+12)
            valid = [v for v in range(Z-12,Z+13) if abs(10*(x-z)-(t-s)*v)<=30_000_000]
            self.assertEqual(actual, (min(valid),max(valid)) if valid else None)


if __name__ == '__main__':
    unittest.main()
