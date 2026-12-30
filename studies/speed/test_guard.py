"""Numerical edges, observable-only contract, differential and non-shared tests."""
import itertools
import random
import unittest
from copy import deepcopy
from guard import compare_rules, review
from gemini_rule import diagnose
from replay import primary_decisions, fixtures, verify_freeze
from position import Observation
from exclude import classify, SPACE

S, U = 'shared', 'unknown'
NONE = (U, U, U)
ALL = (S, S, S)
NOMINAL = (S, U, U)
GUARDED = (S, U, S)
Z = 20_000_000


def sample(a=1_400_000, b=None, ty=0, py=0):
    if b is None:
        b = a
    return [dict(local=Z+a, radio=Z+b, reference=Z, track_x=0,
                 track_y=ty, packet_x=0, packet_y=py) for _ in range(8)]


def inputs(rows):
    x = [Observation(p['local'], p['radio'], p['reference'], p['track_x'], p['packet_x'], '?')
         for p in rows]
    y = [(p['track_y'], p['packet_y']) for p in rows]
    return x, y


def clear_ref(p):
    p['reference'] = p['packet_x'] = p['packet_y'] = None


class GuardChecks(unittest.TestCase):
    def triad(self, rows, expected):
        self.assertEqual(compare_rules(rows), expected)
        self.assertEqual(diagnose(rows), expected[0])
        self.assertEqual(classify(U,*inputs(rows), SPACE)[1], expected[0])

    def test_freeze_and_examples(self):
        verify_freeze()
        self.assertEqual(fixtures(), {'total':11, 'different':[], 'shared':5})

    def test_strict_speed_both_signs(self):
        for d in (-1,1):
            for delta, result in ((320_000, NONE), (320_001, NOMINAL),
                                  (1_320_000, NOMINAL), (1_320_001, ALL)):
                self.triad(sample(d*delta),result)

    def test_tight_channel_either_sign(self):
        for d in (-1,1):
            for a,b in [(1_320_001,1_200_000),(1_200_000,1_320_001)]:
                self.triad(sample(d*a,d*b), GUARDED)

    def test_channel_can_change_with_age(self):
        rows = sample(1_340_000,1_190_000)
        for p in rows[::2]:
            p['local'], p['radio'] = p['radio'], p['local']
        self.triad(rows, GUARDED)

    def test_one_strong_reading_requires_two_supports(self):
        rows = sample(500_000)
        rows[7]['reference'] -= 1_000_000
        clear_ref(rows[3])
        clear_ref(rows[4])
        self.triad(rows, GUARDED)
        clear_ref(rows[5])
        self.triad(rows, NONE)

    def test_wrong_sign_cannot_lend_certificate(self):
        rows = sample(500_000)
        rows[7]['reference'] += 2_000_000
        self.triad(rows, NOMINAL)
        for p in rows[3:7]:
            p['packet_y'] = 600_000
        self.triad(rows, NONE)

    def test_same_vote_must_be_certified_and_strong(self):
        rows = sample(500_000)
        rows[7].update(reference=Z-1_000_000, packet_y=600_000)
        self.triad(rows, NOMINAL)

    def test_spacing_equality(self):
        self.triad(sample(py=600_000), NONE)
        self.triad(sample(py=599_999), ALL)
        self.triad(sample(ty=1_500_000,py=2_100_000), NONE)

    def test_position_boundary(self):
        rows = sample()
        for p in rows:
            p['packet_x'] = 3_000_000
        self.triad(rows, ALL)
        for p in rows:
            p['packet_x'] += 1
        self.triad(rows, NONE)

    def test_no_positive_position(self):
        rows = sample()
        for p in rows:
            p['track_x'] = p['track_y'] = None
        self.triad(rows, NONE)

    def test_empty_target_interval(self):
        rows = sample()
        rows[0]['track_y'] = 3_000_001
        self.triad(rows, NONE)

    def test_missing_track_does_not_exclude_an_age(self):
        rows = sample()
        rows[4].update(track_x=None, track_y=None, local=Z+550_000,radio=Z+550_000)
        clear_ref(rows[3])
        self.triad(rows,NOMINAL)
        rows[4]['radio'] = None
        self.triad(rows,NONE)

    def test_bad_nominal_or_missing_speed(self):
        self.triad(sample(2_000_000,0),NONE)
        self.triad(sample(2_000_000,-2_000_000),NONE)
        rows = sample()
        rows[3]['local'] = None
        self.triad(rows, NONE)

    def test_earlier_answer_is_protected(self):
        checks = dict(bounds_justified=True, independent_track=True, fixed_geometry=True,
                      paired_packet=True, valid_ages=True)
        self.assertEqual(review(U,sample(),**checks),S)
        for name in checks:
            self.assertEqual(review(U,sample(),**dict(checks,**{name:False})), U)
        self.assertEqual(review(U,sample()),U)
        for state in ('shared','cadence','local','outage','external'):
            self.assertEqual(review(state, sample(), **checks),state)
            out = primary_decisions(state,*inputs(sample()))
            self.assertEqual(out,(state,state,state,state,'',state,state))

    def test_provenance_free(self):
        rows = sample()
        old = deepcopy(rows)
        self.triad(rows,ALL)
        self.assertEqual(old,rows)
        with self.assertRaises(ValueError):
            compare_rules(rows[:-1])

    def test_worst_case_corner_under_nonshared(self):
        for a,b,z,extra in itertools.product((-120_000,120_000),(-120_000,120_000),
                                             (-200_000,200_000),(-1_000_000,1_000_000)):
            rows = sample(a,b)
            for p in rows:
                p['reference'] += z+extra
            self.assertEqual(compare_rules(rows)[2],U)
            self.assertEqual(compare_rules(rows)[1],U)

    def test_bound_violation_is_observable(self):
        rows = sample(0)
        for p in rows:
            p['reference'] -= 1_500_000
        self.triad(rows,ALL)

    def test_boundary_grid(self):
        # Exhaustive on this finite grid, not all physically possible windows.
        values = (-1_320_001,-1_320_000,-320_001,-320_000,0,320_000,320_001,1_320_000,1_320_001)
        for a, b, y in itertools.product(values, values, (-600_000,-599_999,0,599_999,600_000)):
            small = (a>320_000 and b>320_000) or (a< -320_000 and b< -320_000)
            small = small and abs(y)<600_000
            expected = (S if small else U, S if small and min(abs(a),abs(b))>1_320_000 else U,
                        S if small and max(abs(a),abs(b))>1_320_000 else U)
            self.triad(sample(a,b,py=y), expected)

    def test_random_windows(self):
        g = random.Random(638301)
        count = 0
        for _ in range(10_000):
            rows = sample(g.choice([-1,1])*g.choice([320_000,320_001,1_320_000,1_320_001,2_000_000]))
            for i,p in enumerate(rows):
                p['track_x'] = i*2_000_000
                p['packet_x'] = (i-g.randint(0,3))*2_000_000
                p['track_y'] = g.randint(-1_500_000,1_500_000)
                p['packet_y'] = g.randint(-1_500_000,1_500_000)
                p['radio'] += g.choice([-1,0,1])
                if g.random()<.13:
                    p['track_x'] = p['track_y'] = None
                if g.random()<.1:
                    clear_ref(p)
                if g.random()<.07:
                    p['local'] = None
                if g.random()<.07:
                    p['radio'] = None
            nominal, wide, guard = compare_rules(rows)
            self.assertEqual(nominal, diagnose(rows))
            self.assertEqual(nominal, classify(U,*inputs(rows),SPACE)[1])
            self.assertTrue(wide in (U,guard) and guard in (U,nominal))
            count += nominal == S
        self.assertGreater(count,100)
        self.assertLess(count,9900)


if __name__ == '__main__':
    unittest.main()
