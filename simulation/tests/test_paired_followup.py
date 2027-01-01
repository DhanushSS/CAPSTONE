"""Test split and observation boundaries for the follow-up experiment."""

import unittest
from copy import deepcopy
from dataclasses import replace
from importlib.util import find_spec

from verdicttrace.paired import decide, residual
from verdicttrace.paired import paired_data as data

HAS_STATS = find_spec("numpy") is not None and find_spec("scipy") is not None
if HAS_STATS:
    from verdicttrace.paired import followup


class ExtraReadingTests(unittest.TestCase):
    def setUp(self):
        self.source = residual.Recorder()
        self.rows = list(data.generate_drive(201, "holdout", 0, observe_source=self.source))

    def test_old_drive_is_unchanged(self):
        self.assertEqual(self.rows, list(data.generate_drive(201, "holdout", 0)))

    def test_reference_channels_and_future_cutoff(self):
        for e, _ in self.rows:
            ((_, row),) = decide.prepare([e])
            readings = self.source.samples[e.event_id]
            samples = residual.features(e, row, readings)
            for side in decide.LAYERS:
                observations = readings[side]
                for changes in ({"actor": "different"}, {"lane": 90}, {"seen_ms": e.tick_ms + 1}):
                    stale = {side: [replace(r, **changes) for r in observations]}
                    test = residual.features(e, row, stale)
                    self.assertIsNone(test[side]["tap"])
                    self.assertEqual(test[side]["residual"], samples[side]["residual"])
                self.assertEqual(set(samples[side]), {"tap", "residual", "common"})

    def test_unknown_without_radio_even_for_large_offset(self):
        limits = {s: {k: {"threshold": 0.25} for k in ("tap", "residual")} for s in decide.LAYERS}
        v = {s: {"tap": 0.9, "residual": 0.3, "common": 0.01} for s in decide.LAYERS}
        rec = {"assessment": {"verdict": "benign"}, "signals": {"can": 0.9, "v2x": None}}
        for method in ("tap", "residual", "common"):
            self.assertEqual(residual.assess(limits, v, rec, method), "unknown")
        rec["signals"]["v2x"] = 0.2
        self.assertEqual(residual.assess(limits, v, rec, "tap"), "suspicious")
        self.assertEqual(residual.assess(limits, v, rec, "common"), "benign")
        rec["assessment"]["verdict"] = "suspicious"
        self.assertEqual(residual.assess(limits, v, rec, "common"), "unknown")
        with self.assertRaises(ValueError):
            residual.assess(limits, v, rec, "truth")

    def test_cutoffs_and_missing_readout_fallback(self):
        base = {s: {"tap": 0.0, "residual": 0.0, "common": 0.0} for s in decide.LAYERS}
        with self.assertRaises(ValueError):
            residual.calibrate([base] * 11)
        limits = residual.calibrate([base] * 14)
        self.assertEqual(limits["can"]["residual"]["threshold"], 0.65)
        self.assertEqual(limits["v2x"]["residual"]["threshold"], 0.27)
        rec = {"signals": {"can": 0.3, "v2x": 0.1}, "assessment": {"verdict": "benign"}}
        changed = deepcopy(base)
        changed["v2x"].update(tap=None, residual=0.28)
        self.assertEqual(residual.assess(limits, changed, rec, "tap"), "suspicious")
        changed["v2x"]["residual"] = None
        self.assertEqual(residual.assess(limits, changed, rec, "tap"), "unknown")

    def test_speed_residual_on_constant_velocity(self):
        e, _ = self.rows[0]
        clean = [
            replace(e.can[0], tx_ms=i * 100, speed_cms=900, accel_cmps2=-40) for i in range(30)
        ]
        self.assertAlmostEqual(0.4, residual.sustained(clean))
        self.assertIsNone(residual.sustained(clean[:7]))
        self.assertIsNone(residual.sustained(clean[:6] + clean[-6:]))

    @unittest.skipUnless(HAS_STATS, "install follow-up dependencies")
    def test_masking_is_reproducible_with_identical_treatment(self):
        statuses = set()
        for i in range(5):
            rows = decide.prepare(e for e, _ in data.generate_drive(106, "transfer", i))
            for e, x in rows:
                masked = followup.hide_radio(e, x)
                self.assertEqual(masked, followup.hide_radio(e, x))
                v, y, hidden = masked
                statuses.add(hidden)
                self.assertEqual(e.can, v.can)
                self.assertEqual(e.event_id, v.event_id)
                if hidden:
                    self.assertFalse(v.v2x)
                    self.assertIsNone(y["v2x"])
        self.assertEqual(statuses, {True, False})

    @unittest.skipUnless(HAS_STATS, "install follow-up dependencies")
    def test_paired_intervals_include_drive_as_unit(self):
        pairs = [
            (
                {"seed": 1, "drive": "a", "verdicts": {"tap": "suspicious", "fixed": "benign"}},
                {"suspicious": i < 4},
            )
            for i in range(10)
        ]
        diff = followup.paired_changes(pairs, "tap", "fixed")
        self.assertEqual(diff["recall"], {"lo": 1.0, "hi": 1.0, "difference": 1.0})
        with self.assertRaises(ValueError):
            followup.paired_changes(pairs[:-1], "tap", "fixed")
