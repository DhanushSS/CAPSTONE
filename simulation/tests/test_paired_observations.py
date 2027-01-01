"""Data boundaries and judgement invariants for the paired simulator."""

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace import io
from verdicttrace.paired import decide
from verdicttrace.paired import paired_data as data


class DriveBoundaryTests(unittest.TestCase):
    def test_whole_drive_splits_and_disjoint_windows(self):
        drives, ids = set(), set()
        for split in data.SIZES:
            # Reuse both the seed and the ordinal to exercise split namespacing.
            for i in range(2):
                rows = list(data.generate_drive(83, split, i))
                self.assertEqual(rows, list(data.generate_drive(83, split, i)))
                self.assertCountEqual([label["cause"] for _, label in rows], list(data.CAUSES))
                drive = rows[0][0].drive
                self.assertNotIn(drive, drives)
                drives.add(drive)
                for j, (event, label) in enumerate(rows):
                    self.assertEqual(event.drive, drive)
                    self.assertEqual(event.event_id, label["event_id"])
                    self.assertNotIn(event.event_id, ids)
                    ids.add(event.event_id)
                    start = j * data.STEP_MS * data.WIDTH
                    self.assertEqual(event.tick_ms, start + 6120)
                    for sample in event.can + event.v2x:
                        self.assertTrue(start < sample.tx_ms <= start + 6000)
                        self.assertLessEqual(sample.tx_ms, sample.seen_ms)

    def test_reject_reused_calibration_drive(self):
        event, _ = next(data.generate_drive(84, "train", 0))
        with self.assertRaisesRegex(ValueError, "overlap"):
            decide.fit(
                decide.prepare([event]), {}, decide.prepare([replace(event, event_id="other")]), {}
            )

    def test_codec_round_trip_without_answers(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "sample"
            data.write_split(root, "holdout", 1, 85)
            events, truth = zip(*data.generate_drive(85, "holdout", 0))
            ids = [e.event_id for e in events]
            self.assertEqual(data.answers(root, ids), dict(zip(ids, truth)))
            with self.assertRaisesRegex(ValueError, "coverage"):
                data.answers(root, ids[:-1])
            (root / "truth.jsonl").unlink()
            self.assertEqual(decide.prepare(data.read_events(root)), decide.prepare(events))
            # Hidden labels are also forbidden as additional metadata.
            rows = list(io.read_rows(root / "events.jsonl"))
            rows[0]["cause"] = truth[0]["cause"]
            io.write_rows(root / "events.jsonl", rows)
            with self.assertRaisesRegex(ValueError, "schema"):
                list(data.read_events(root))

    def test_outage_and_wrong_actor_leave_no_radio_score(self):
        by_cause = {label["cause"]: event for event, label in data.generate_drive(86, "holdout", 0)}
        self.assertTrue(by_cause["unrelated_actor"].v2x)
        self.assertFalse(by_cause["radio_outage"].v2x)
        for name in ("radio_outage", "unrelated_actor"):
            self.assertIsNone(decide.extract(by_cause[name], "v2x"))
            self.assertIsNotNone(decide.extract(by_cause[name], "can"))


class ObservationTests(unittest.TestCase):
    def setUp(self):
        samples = tuple(
            io.Observation(t, t + 5, "local", 1, t, 1000, 0) for t in range(100, 6001, 100)
        )
        self.event = data.Event("id", "drive", "local", 1, 6120, samples, samples[1::2])

    def test_exclude_future_wrong_actor_lane_and_previous_window(self):
        for layer in decide.LAYERS:
            seq = getattr(self.event, layer)
            changed = replace(seq[-1], accel_cmps2=999)
            extras = (
                replace(changed, seen_ms=6121),
                replace(changed, tx_ms=6200, seen_ms=6205),
                replace(changed, actor="nearby"),
                replace(changed, lane=2),
                replace(changed, tx_ms=0, seen_ms=120),
                replace(changed, seen_ms=5999),
            )
            expected = decide.extract(self.event, layer)
            self.assertIsNotNone(expected)
            extended = replace(self.event, **{layer: extras + seq})
            self.assertEqual(decide.extract(extended, layer), expected)
            # An otherwise identical conflict at exactly the deadline is visible.
            at_cut = replace(self.event, **{layer: seq + (replace(changed, seen_ms=6120),)})
            self.assertIsNone(decide.extract(at_cut, layer))

    def test_duplicates_order_conflict_and_staleness(self):
        seq = self.event.can
        get = lambda samples: decide.extract(replace(self.event, can=samples), "can")
        self.assertEqual(get(seq), get(seq[::-1] + seq))
        conflict = replace(seq[13], speed_cms=1111)
        self.assertIsNone(get((conflict,) + seq))
        self.assertIsNone(get(seq + (conflict,)))
        self.assertIsNone(get(seq[:-6]))  # Last observation is 720 ms old.
        self.assertIsNone(get(seq[-9:] * 10))  # Repetitions cannot fill a window.

    def test_identifiers_and_absolute_clock_are_not_features(self):
        def shift(seq):
            return tuple(
                replace(x, tx_ms=x.tx_ms + 6000, seen_ms=x.seen_ms + 6000, actor="other", lane=2)
                for x in seq
            )

        clone = data.Event(
            "new", "another", "other", 2, 12120, shift(self.event.can), shift(self.event.v2x)
        )
        for layer in decide.LAYERS:
            old, new = (decide.extract(e, layer) for e in (self.event, clone))
            self.assertEqual(old.values, new.values)
            self.assertEqual(new.peak_ms, old.peak_ms + 6000)


class DecisionTests(unittest.TestCase):
    def assess(self, can, radio, gap=400, **kwargs):
        # Constant leaf scores isolate decision boundaries from model fitting.
        row = {
            side: decide.Features((0.0,) * 6, peak) if value is not None else None
            for side, value, peak in [("can", can, 2000), ("v2x", radio, 2000 + gap)]
        }
        model = {
            "layers": {"can": [{"score": can}], "v2x": [{"score": radio}]},
            "cutoffs": {"low": 0.25, "high": 0.75},
        }
        return decide.decide(model, row, **kwargs)[0]

    def test_exact_ties_and_overlapping_scores_abstain(self):
        for score in (0.25, 0.5, 0.75):
            result = self.assess(score, 0.1)
            self.assertEqual((result["verdict"], result["action"]), ("unknown", "review"))
        self.assertEqual(self.assess(0.5, 0.1, mode="fixed")["verdict"], "unknown")
        self.assertEqual(self.assess(0.24, 0.1)["verdict"], "benign")
        self.assertEqual(self.assess(0.76, 0.1)["verdict"], "suspicious")

    def test_missing_layer_vetoes_only_the_paired_decision(self):
        for a, b in ((0.95, None), (None, 0.95), (None, None)):
            result = self.assess(a, b)
            self.assertEqual(result["reason"], "incomplete_or_unmatched")
            self.assertEqual(result["verdict"], "unknown")
        self.assertEqual(self.assess(0.95, None, mode="can")["verdict"], "suspicious")
        self.assertEqual(self.assess(None, 0.1, mode="v2x")["verdict"], "benign")

    def test_coincidence_changes_priority_only(self):
        for peak, bonus in ((0.74, 0.04), (0.75, 0.04), (0.95, 0.04), (0.99, 0.01)):
            timed = self.assess(peak, 0.6)
            baseline = self.assess(peak, 0.6, timing=False)
            self.assertEqual(self.assess(peak, 0.6, gap=401), baseline)
            self.assertEqual(timed["timing_bonus"], bonus)
            for key in ("raw_score", "support", "verdict", "reason", "action"):
                self.assertEqual(timed[key], baseline[key])
        self.assertEqual(self.assess(0.74, 0.6)["verdict"], "unknown")
        self.assertEqual(self.assess(0.9, 0.5)["timing_bonus"], 0.0)
        self.assertEqual(self.assess(0.9, 0.9, mode="can")["timing_bonus"], 0.0)


if __name__ == "__main__":
    unittest.main()
