"""Small numerical checks and ordering invariants for the optional DYNOTEARS study."""

import unittest
from copy import deepcopy
from dataclasses import replace
from importlib.util import find_spec
from unittest.mock import patch

from verdicttrace.paired import decide
from verdicttrace.paired import paired_data as data

HAS_STATS = find_spec("numpy") is not None and find_spec("scipy") is not None
if HAS_STATS:
    import numpy as np

    from verdicttrace.paired import lag_study as lag


@unittest.skipUnless(HAS_STATS, "install follow-up dependencies")
class StructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sets = {
            s: decide.prepare(e for e, _ in data.generate_drive(917, s, 0))
            for s in ("train", "holdout", "transfer")
        }

    def test_joint_objective_gradient(self):
        gen = np.random.default_rng(222)
        x = gen.normal(size=(50, 8))
        vec = gen.uniform(0.01, 0.18, 64)
        args = (x.T @ x / 50, 4.5, 0.7)
        _, grad = lag._objective(vec, *args)
        eps = 1e-5
        for i, basis in enumerate(np.eye(64)):
            right = lag._objective(vec + eps * basis, *args)[0]
            left = lag._objective(vec - eps * basis, *args)[0]
            self.assertAlmostEqual(grad[i], (right - left) / (2 * eps), places=7)

    def test_stream_never_bridges_missing_endpoint(self):
        base = self.sets["train"][0][0]
        x = base.can[0]
        seq = tuple(
            replace(
                x,
                actor=base.actor,
                lane=base.lane,
                tx_ms=t,
                seen_ms=t + 1,
                speed_cms=t // 10,
                accel_cmps2=100,
            )
            for t in range(100, 6001, 100)
        )
        e = replace(base, can=seq, tick_ms=6120)
        intervals = lag._stream(e, "can")
        self.assertEqual(len(intervals), 14)
        self.assertEqual(set(intervals.values()), {(1.0, 1.0)})
        gap = replace(e, can=tuple(o for o in seq if o.tx_ms != 2400))
        self.assertEqual(set(intervals) - set(lag._stream(gap, "can")), {2400, 2800})
        late = replace(e, can=seq + (replace(seq[1], seen_ms=9900),))
        self.assertEqual(intervals, lag._stream(late, "can"))
        self.assertEqual(
            lag._stream(replace(e, can=seq + (replace(seq[2], speed_cms=9),)), "can"), {}
        )

    def test_valid_structure_and_no_future_or_missing_bonus(self):
        info, bonus = lag._fit(self.sets["train"])
        self.assertLessEqual(info["h_before_threshold"], lag.TOL)
        self.assertEqual(bonus(None), 0.0)
        self.assertTrue((np.diagonal(info["w"]) == 0.0).all())
        for e, x in self.sets["holdout"]:
            self.assertIsNone(lag._pairs(e, dict(x, v2x=None)))
            self.assertTrue(0 <= bonus(lag._pairs(e, x)) <= 0.04)

    def test_ranking_blind_to_labels_and_no_verdict_mutation(self):
        prep = {k: self.sets[k] for k in ("holdout", "transfer")}
        predictions = {
            k: [
                {
                    "event_id": e.event_id,
                    "drive": e.drive,
                    "tick_ms": e.tick_ms,
                    "assessment": {"raw_score": 0.2, "score": 0.2, "action": "review"},
                    "signals": {"can": 0.4, "v2x": 0.3},
                }
                for e, _ in rows
            ]
            for k, rows in prep.items()
        }
        before = deepcopy(predictions)
        with patch.object(lag, "_fit", return_value=({}, lambda a: 0.01 if a is not None else 0)):
            selected = []
            for truth in (True, False):
                labels = {
                    r["event_id"]: {"suspicious": truth}
                    for seq in predictions.values()
                    for r in seq
                }
                result = lag.study(self.sets["train"], predictions, labels, prep)
                selected.append(result["arms"]["dynotears"]["selected"])
                self.assertEqual(result["arms"]["dynotears"]["positives"], 10 * truth)
            self.assertEqual(selected[0], selected[1])
            self.assertEqual(before, predictions)
            with self.assertRaises(ValueError):
                lag.study(prep["holdout"], predictions, {}, prep)
            predictions["transfer"][0]["tick_ms"] += 1
            with self.assertRaises(ValueError):
                lag.study(self.sets["train"], predictions, {}, prep)
