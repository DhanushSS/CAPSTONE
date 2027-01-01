"""Offline Episode regression tests. No network, archives or model refit required."""
import math
from pathlib import Path
import random
import sys
import unittest

import numpy as np

# evaluate.py imports its sibling policy module by its short name.
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from policy import Action, BASE, CARRY, Decision, Episode, NEAR_STOP, NS
    from evaluate import contexts, rules
finally:
    sys.path.pop(0)

MS = 1_000_000
ALLOW = Decision(Action.ALLOW, 'below_cutoff', None)
CURRENT = Decision(Action.REVIEW, 'current_score', None)
HOLD = Decision(Action.QUARANTINE, 'strict_current_score', None)


def supported(ms):
    return Decision(Action.REVIEW, 'continuous_stop', ms)


def observe(ep, t, score=CARRY, *, speed=0., alias=0, delay=0):
    return ep.observe(alias, t - delay, t, speed, score)


class PolicyTests(unittest.TestCase):
    def test_invalid_configuration(self):
        for args in (dict(seconds=0), dict(seconds=-1), dict(seconds=60.1),
                     dict(seconds=math.nan), dict(base=1.1), dict(base=.1, minimum=.2),
                     dict(minimum=-.1), dict(minimum=math.nan), dict(hold=.5),
                     dict(hold=1.02), dict(hold=math.nan)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                Episode(**args)

    def test_invalid_observation_has_no_side_effects(self):
        for sent, received, speed, score in (
                (-1, 2*NS, 0., 1.), (3*NS, 2*NS, 0., 1.), (0, NS-1, 0., 1.),
                (math.nan, 2*NS, 0., 1.), (NS, math.nan, 0., 1.),
                (math.inf, math.inf, 0., 1.), (NS, math.inf, 0., 1.),
                (-math.inf, NS, 0., 1.), (NS, -math.inf, 0., 1.),
                (2*NS, 3*NS, -1., 1.), (2*NS, 3*NS, math.inf, 1.),
                (2*NS, 3*NS, math.nan, 1.), (2*NS, 3*NS, 0., math.nan),
                (2*NS, 3*NS, 0., 1.01), (2*NS, 3*NS, 0., -.01)):
            with self.subTest(args=(sent, received, speed, score)):
                ep = Episode()
                observe(ep, NS, BASE)
                with self.assertRaises(ValueError):
                    ep.observe(0, sent, received, speed, score)
                self.assertEqual(observe(ep, 2*NS), supported(1000))

    def test_nonfinite_timestamp_before_first_packet(self):
        ep = Episode()
        with self.assertRaises(ValueError):
            ep.observe(1, 0, math.inf, 0., BASE)
        self.assertEqual(observe(ep, 0, alias=1), ALLOW)

    def test_thresholds_and_unseeded_aliases(self):
        ep = Episode()
        self.assertEqual(observe(ep, 0, 0.), ALLOW)
        self.assertEqual(observe(ep, NS, math.nextafter(BASE, 0.)), ALLOW)
        self.assertEqual(observe(ep, 2*NS, BASE), CURRENT)
        self.assertEqual(observe(ep, 3*NS, math.nextafter(CARRY, 0.)), ALLOW)
        # A weak observation preserves continuity but cannot reset the timer.
        self.assertEqual(observe(ep, 4*NS, CARRY), supported(2000))
        self.assertEqual(observe(ep, 5*NS, 1.), CURRENT)
        self.assertEqual(observe(ep, 6*NS, CARRY), supported(1000))

    def test_alias_and_receiver_isolation(self):
        first, second = Episode(), Episode()
        self.assertEqual(observe(first, 0, BASE, alias=5), CURRENT)
        self.assertEqual(observe(first, 0, CARRY, alias=6), ALLOW)
        self.assertEqual(observe(second, NS, CARRY, alias=5), ALLOW)
        self.assertEqual(observe(first, NS, CARRY, alias=5), supported(1000))
        self.assertEqual(observe(first, NS, BASE, alias=6), CURRENT)
        self.assertEqual(observe(first, 2*NS, CARRY, alias=5, speed=1.), ALLOW)
        self.assertEqual(observe(first, 2*NS, CARRY, alias=6), supported(1000))

    def test_motion_clears_and_moving_hit_cannot_seed(self):
        for speed in (NEAR_STOP, 11.):
            with self.subTest(speed=speed):
                ep = Episode()
                observe(ep, 0, BASE)
                self.assertEqual(observe(ep, NS, speed=math.nextafter(NEAR_STOP, 0.)),
                                 supported(1000))
                self.assertEqual(observe(ep, 2*NS, speed=speed), ALLOW)
                self.assertEqual(observe(ep, 3*NS), ALLOW)
                self.assertEqual(observe(ep, 4*NS, BASE, speed=speed), CURRENT)
                self.assertEqual(observe(ep, 5*NS), ALLOW)

    def test_timer_expiry_without_moderate_reseeding(self):
        for seconds in (5, 15):
            with self.subTest(seconds=seconds):
                ep = Episode(seconds=seconds)
                observe(ep, 0, BASE)
                for t in range(1, seconds + 1):
                    self.assertEqual(observe(ep, t*NS), supported(1000*t))
                self.assertEqual(observe(ep, seconds*NS + 20*MS), ALLOW)
                self.assertEqual(observe(ep, (seconds+1)*NS), ALLOW)

    def test_expiry_one_nanosecond_after_horizon(self):
        for offset, expected in ((0, supported(5000)), (1, ALLOW)):
            ep = Episode()
            observe(ep, 0, BASE)
            observe(ep, 2*NS)
            observe(ep, 4*NS)
            self.assertEqual(observe(ep, 5*NS+offset), expected)

    def test_ages_use_receive_time_and_round_down(self):
        ep = Episode()
        observe(ep, NS, BASE, delay=100*MS)
        self.assertEqual(observe(ep, NS+99*MS+999999, delay=30*MS), supported(99))

    def test_send_gap_bounds_and_out_of_order_delivery(self):
        # Each reception gap is exactly one second. Vary the transmit timestamp alone.
        for gap, expected in ((-1, ALLOW), (0, ALLOW), (20*MS-1, ALLOW),
                              (20*MS, supported(1000)), (2500*MS, supported(1000)),
                              (2500*MS+1, ALLOW)):
            with self.subTest(gap=gap):
                ep = Episode()
                ep.observe(9, NS, 3*NS, 0., BASE)
                self.assertEqual(ep.observe(9, NS+gap, 4*NS, 0., CARRY), expected)
                if expected == ALLOW:
                    self.assertEqual(ep.observe(9, 2*NS+gap, 5*NS, 0., CARRY), ALLOW)

    def test_receive_gap_bounds_and_missing_messages(self):
        # Transmit gap stays legal. Duplicate or excessively late arrivals break the chain.
        for gap, expected in ((0, ALLOW), (1, supported(0)), (2500*MS, supported(2500)),
                              (2500*MS+1, ALLOW), (7*NS, ALLOW)):
            with self.subTest(gap=gap):
                ep = Episode(seconds=15)
                ep.observe(1, 0, NS, 0., BASE)
                self.assertEqual(ep.observe(1, NS, NS+gap, 0., CARRY), expected)
                if expected == ALLOW:
                    self.assertEqual(ep.observe(1, 2*NS, 2*NS+gap, 0., CARRY), ALLOW)

    def test_high_after_a_gap_starts_a_fresh_episode(self):
        ep = Episode()
        observe(ep, 0, BASE)
        self.assertEqual(observe(ep, 4*NS, BASE), CURRENT)
        self.assertEqual(observe(ep, 5*NS), supported(1000))

    def test_strict_cutoff_applies_only_to_current_score(self):
        ep = Episode(hold=.99)
        self.assertEqual(observe(ep, 0, math.nextafter(.99, 0.)), CURRENT)
        self.assertEqual(observe(ep, NS, .99), HOLD)
        self.assertEqual(observe(ep, 2*NS, CARRY), supported(1000))
        self.assertEqual(observe(ep, 3*NS, 1., speed=9.), HOLD)
        self.assertEqual(observe(ep, 4*NS, CARRY), ALLOW)
        self.assertEqual(observe(Episode(hold=BASE), 0, BASE), HOLD)
        self.assertEqual(observe(Episode(hold=1.01), 0, 1.), CURRENT)

    def test_custom_review_thresholds(self):
        ep = Episode(minimum=.3, base=.7, seconds=.5)
        self.assertEqual(observe(ep, 0, .7), CURRENT)
        self.assertEqual(observe(ep, 500*MS, .3), supported(500))
        self.assertEqual(observe(ep, 600*MS, .6), ALLOW)

    def test_stale_aliases_are_evicted(self):
        ep = Episode()
        for k in range(100):
            observe(ep, 0, BASE, alias=k)
        observe(ep, 6*NS, BASE, alias=200)
        self.assertEqual(set(ep.state), {200})


def streams(seed):
    """Simulate receiver files with interleaved senders, temporary aliases and gaps."""
    rng = random.Random(seed)
    for rx in range(4):
        packets = []
        for sender in range(7):
            sent = NS + rng.randrange(0, 500*MS)
            for i in range(95):
                sent += rng.choice((100, 250, 500, 1000))*MS
                if i == 55:
                    sent += 3*NS
                if i not in (0, 1) and rng.random() < .06:
                    continue
                alias = sender + (10 if i >= 70 else 0)
                delay = rng.randint(1, 45)*MS
                if i == 60:
                    delay += 1200*MS
                moving = 34 <= i < 45 or 81 <= i < 86
                speed = rng.uniform(1., 20.) if moving else rng.uniform(0., .18)
                if i == 0:
                    score = BASE if rx % 2 == 0 else CARRY
                elif i < 31:
                    score = CARRY
                else:
                    score = rng.choice([.01, .36, .369, CARRY, .8, BASE, .95, .99, 1.])
                packets.append((sent+delay, alias, sent, speed, score))
        for received, alias, sent, speed, score in sorted(packets):
            yield (rx, alias, sent, received), speed, score


class EvaluationParityTests(unittest.TestCase):
    def test_generated_receivers_match_batch_evaluation(self):
        cuts = dict(strict=.98, episode=.36)
        for seed in (16, 1101, 8888):
            rows = list(streams(seed))
            meta, speeds, scores = map(np.asarray, zip(*rows))
            masks = contexts(meta, speeds, scores)
            batch = rules(scores, masks, cuts)
            # Require a nontrivial comparison. Some long-stop messages must change.
            self.assertTrue(np.any(batch['episode15'] & ~batch['episode']))
            self.assertTrue(np.any(batch['episode_tuned'] & ~batch['episode']))
            self.assertTrue(np.any(batch['strict']))
            for key, seconds, minimum in (('episode', 5, CARRY), ('episode15', 15, CARRY),
                                           ('episode_tuned', 5, cuts['episode'])):
                with self.subTest(seed=seed, rule=key):
                    current_rx = None
                    actions = []
                    for (rx, alias, sent, received), speed, score in rows:
                        if current_rx != rx:
                            ep = Episode(seconds=seconds, minimum=minimum, hold=cuts['strict'])
                            current_rx = rx
                        actions.append(ep.observe(alias, sent, received, speed, score).action)
                    expected = np.where(batch['strict'], Action.QUARANTINE,
                                        np.where(batch[key], Action.REVIEW, Action.ALLOW))
                    np.testing.assert_array_equal(actions, expected)


if __name__ == '__main__':
    unittest.main()
