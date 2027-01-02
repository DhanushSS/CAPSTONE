"""Observation boundaries, decision invariants and reproducibility of the paired targets."""

import hashlib
import unittest
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace import io
from verdicttrace.paired import decide, dependence, followup, paired_data, residual
from verdicttrace.paired import target_policy as policy
from verdicttrace.paired import target_study as study


class ObservationTests(unittest.TestCase):
    def test_original_packets_labels_and_readouts_unchanged(self):
        # SHA-256 computed from the unmodified e4841d1 generator.
        fingerprint = hashlib.sha256()
        for split, smooth, bias in (
            ("holdout", False, False),
            ("holdout", False, True),
            ("transfer", False, False),
            ("transfer", True, False),
        ):
            reader = residual.Recorder()
            for event, label in paired_data.generate_drive(
                301,
                split,
                1,
                observe_source=reader,
                smooth=smooth,
                shared_bias=bias,
                observe_capture=study.Capture(),
            ):
                refs = {
                    s: [asdict(v) for v in a] for s, a in reader.samples[event.event_id].items()
                }
                fingerprint.update(io.canonical((asdict(event), label, refs)))
        self.assertEqual(
            fingerprint.hexdigest(),
            "2c848586a983e00915654646075ce459989727ddbcee5516bb7c408d753cd37b",
        )

    def test_capture_does_not_remove_faults_and_does_not_receive_labels(self):
        values = {}

        def save(eid, side, actor, lane, tx, value):
            values[eid, side, tx] = value

        for e, label in paired_data.generate_drive(301, "holdout", 1, observe_capture=save):
            for side in decide.LAYERS:
                differences = [
                    values[e.event_id, side, x.tx_ms] != x.accel_cmps2 for x in getattr(e, side)
                ]
                self.assertEqual(any(differences), side in label["layers"])

    def test_damage_control_is_matched_and_loss_is_nested(self):
        log = study.Capture()
        different = False
        for e, t in paired_data.generate_drive(302, "holdout", 2, observe_capture=log):
            samples = log.views(e)
            for side in decide.LAYERS:
                early, late, lossy = [samples[k][side] for k in ("journal", "late", "lossy")]
                self.assertTrue(set(lossy) <= set(early))
                self.assertEqual(
                    [replace(a, value=0) for a in early], [replace(b, value=0) for b in late]
                )
                if not t["suspicious"]:
                    self.assertEqual(early, late)
                different |= early != late
        self.assertTrue(different)

    def test_gap_filters_foreign_conflicting_stale_and_future(self):
        e = next(paired_data.generate_drive(303, "holdout", 1))[0]
        refs = [
            dependence.Sample(o.actor, o.lane, o.tx_ms, o.seen_ms, o.accel_cmps2 / 100 + 0.3)
            for o in e.can
        ]
        self.assertTrue(policy.gap(e, "can", refs).significant)
        for changes in (
            {"actor": "foreign"},
            {"lane": 55},
            {"seen_ms": e.tick_ms + 1},
            {"seen_ms": -1},
            {"value": float("nan")},
        ):
            self.assertIsNone(policy.gap(e, "can", [replace(x, **changes) for x in refs]))
        self.assertIsNone(policy.gap(e, "can", refs + [replace(refs[-2], value=100)]))
        self.assertIsNone(policy.gap(e, "can", refs[-5:]))
        self.assertIsNone(policy.gap(e, "can", [r for r in refs if r.tx_ms < e.tick_ms - 690]))
        self.assertIsNone(policy.gap(replace(e, can=()), "can", refs))

    def test_masked_radio_cannot_supply_capture(self):
        log = study.Capture()
        for e, _ in paired_data.generate_drive(303, "transfer", 1, observe_capture=log):
            event, row, masked = followup.hide_radio(e, {s: 1 for s in decide.LAYERS})
            if masked:
                layers = {"can": policy.Layer(0, None, False), "v2x": row["v2x"]}
                for readings in log.views(e).values():
                    self.assertIsNone(policy.comparisons(event, layers, readings)["v2x"])
                return
        self.fail("test fixture needs a masked event")


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.layers = {s: policy.Layer(0, 0, False) for s in decide.LAYERS}

    def test_no_new_clearance_and_advisory_only_single_layer(self):
        for prior in ("unknown", "suspicious"):
            self.assertEqual(policy.classify(self.layers, prior), "unknown")
        partial = dict(self.layers, v2x=None)
        self.assertEqual(policy.classify(partial, "benign", local=True), "unknown")
        reading = {"can": policy.Gap(10, 0.4)}
        self.assertEqual(policy.classify(partial, "unknown", reading), "unknown")
        self.assertEqual(policy.classify(partial, "unknown", reading, local=True), "suspicious")
        self.assertEqual(
            policy.classify(dict.fromkeys(self.layers), "unknown", reading, local=True), "unknown"
        )

    def test_missing_journal_falls_back_per_layer_and_agreement_is_bounded(self):
        for side in self.layers:
            layers = self.layers | {side: policy.Layer(0.85, 0.31, False)}
            self.assertEqual(policy.classify(layers, "unknown"), "suspicious")
            self.assertEqual(
                policy.classify(layers, "unknown", dict.fromkeys(self.layers)),
                policy.classify(layers, "unknown"),
            )
            strong = layers | {side: policy.Layer(1.2, 0.0, False)}
            self.assertEqual(
                policy.classify(strong, "unknown", {side: policy.Gap(10, 0.0)}), "suspicious"
            )

    def test_gates_include_unknowns_and_strict_false_flag_count(self):
        row = {"positives": 1200, "negatives": 1800, "tp": 1080, "fp": 120}
        self.assertTrue(study.verdict_gate(row, "f1", 90))
        self.assertFalse(study.verdict_gate(dict(row, tp=1079), "f1", 90))
        self.assertFalse(study.verdict_gate(dict(row, fp=100), "fp", 100))
        self.assertTrue(study.verdict_gate(dict(row, fp=99), "fp", 100))
        with self.assertRaises(ValueError):
            study.verdict_gate(dict(row, negatives=900), "fp", 100)
        unresolved = [
            ({"verdicts": {"test": v}, "outcomes": {"test": "received"}}, {"suspicious": True})
            for v in ("suspicious", "unknown")
        ]
        self.assertAlmostEqual(followup.counts(unresolved, "test")["f1"], 2 / 3, places=6)

    def test_bootstrap_requires_whole_drives_and_matches_arms(self):
        pairs = [
            (
                {
                    "seed": i,
                    "drive": j,
                    "verdicts": dict.fromkeys(study.POLICIES, "suspicious" if layers else "benign"),
                },
                {"cause": name, "suspicious": bool(layers)},
            )
            for i in range(5)
            for j in range(60)
            for name, layers in paired_data.CAUSES.items()
        ]
        stats = study.bootstrap(pairs)
        self.assertEqual(stats["journal"]["f1_low"], 1.0)
        self.assertEqual(stats["journal"]["d_f1_high"], 0)
        with self.assertRaises(ValueError):
            study.bootstrap(pairs[1:])

    def test_verify_detects_changes(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            a, b = p / "a", p / "b"
            a.mkdir()
            b.mkdir()
            for folder in (a, b):
                for name in (
                    "overall.csv",
                    "by_cause.csv",
                    "by_seed.csv",
                    "prevalence.csv",
                    "targets.csv",
                    "evidence.csv",
                    "manifest.json",
                ):
                    (folder / name).write_text(name)
            study.verify(a, b)
            (b / "targets.csv").write_text("changed")
            with self.assertRaises(ValueError):
                study.verify(a, b)
