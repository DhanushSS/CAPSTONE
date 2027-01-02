import unittest
from collections import defaultdict
from dataclasses import replace

from verdicttrace.paired import dependence, paired_data
from verdicttrace.paired import reliability as r
from verdicttrace.paired import reliability_audit as audit
from verdicttrace.paired import reliability_study as study
from verdicttrace.paired import target_policy as old


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.e = next(paired_data.generate_drive(301, "holdout", 1))[0]
        self.refs = [
            dependence.Sample(s.actor, s.lane, s.tx_ms, s.seen_ms, s.accel_cmps2 / 100)
            for s in self.e.can
        ]
        self.layers = {s: old.Layer(0, 0, False) for s in ("can", "v2x")}
        self.gaps = dict.fromkeys(
            self.layers, r.Record(old.Gap(15, 0.01), old.Gap(15, 0.01), False)
        )

    def test_isolated_outlier_removal_and_unchanged_source(self):
        noisy = list(self.refs)
        noisy[-2] = replace(noisy[-2], value=noisy[-2].value - 5)
        a = r.record(self.e, "can", noisy)
        self.assertTrue(a.isolated)
        self.assertTrue(a.raw.significant)
        self.assertEqual(a.cleaned.count, a.raw.count - 1)
        self.assertFalse(a.cleaned.significant)
        result = r.compare(self.layers, "benign", dict(self.gaps, can=a))
        self.assertEqual(result["prior"].verdict, "suspicious")
        self.assertEqual(result["checked"].verdict, "unknown")
        self.assertEqual(result["resilient"].reason, "isolated_sample")
        self.assertEqual(noisy[-2].value, self.refs[-2].value - 5)

    def test_sustained_disagreement_is_preserved(self):
        shifted = [replace(a, value=a.value + 0.6) for a in self.refs]
        g = r.record(self.e, "can", shifted)
        self.assertFalse(g.isolated)
        self.assertTrue(g.cleaned.significant)
        for decision in r.compare(self.layers, "benign", dict(self.gaps, can=g)).values():
            self.assertEqual(decision.verdict, "suspicious")

    def test_no_recursive_trimming_or_insufficient_support(self):
        changes = list(self.refs)
        for i in [-2, -3]:
            changes[i] = replace(changes[i], value=changes[i].value + 2)
        self.assertFalse(r.record(self.e, "can", changes).isolated)
        self.assertIsNone(r.record(self.e, "can", changes[-5:]).raw)
        six = self.refs[-26::5]
        six[-2] = replace(six[-2], value=six[-2].value + 2)
        point = r.record(self.e, "can", six)
        self.assertTrue(point.isolated)
        self.assertIsNone(point.cleaned)

    def test_deadline_actor_and_conflicts(self):
        for change in (
            {"actor": "other"},
            {"lane": 15},
            {"seen_ms": self.e.tick_ms + 1},
            {"value": float("nan")},
        ):
            self.assertIsNone(
                r.record(self.e, "can", [replace(x, **change) for x in self.refs]).raw
            )
        clash = self.refs + [replace(self.refs[-1], value=6.0)]
        self.assertIsNone(r.record(self.e, "can", clash).cleaned)

    def test_sender_evidence_can_override_record_agreement(self):
        close = dict(self.layers, can=old.Layer(0.4, 0.02, False))
        self.assertEqual(r.compare(close, "unknown", self.gaps)["checked"].verdict, "unknown")
        bad = dict(self.layers, can=old.Layer(0.4, 0.38, False))
        outcomes = r.compare(bad, "unknown", self.gaps)
        self.assertEqual(outcomes["prior"].verdict, "unknown")
        self.assertEqual(outcomes["checked"].reason, "sender_and_motion")
        self.assertEqual(outcomes["resilient"].verdict, "suspicious")

    def test_severe_motion_is_separate_from_corroboration(self):
        for val, warn in [(0.89, False), (0.84, True)]:
            row = dict(self.layers, can=old.Layer(val, 0.001, warn))
            decisions = r.compare(row, "unknown", self.gaps)
            self.assertEqual(decisions["checked"].verdict, "unknown")
            self.assertEqual(decisions["resilient"].reason, "strong_motion")

    def test_no_incomplete_alert_or_new_clearance(self):
        row = {"can": old.Layer(0.8, 0.4, False), "v2x": None}
        for v in r.compare(row, "benign", self.gaps).values():
            self.assertEqual(v.verdict, "unknown")
            self.assertIsNone(v.bundle)
        for v in r.compare(self.layers, "suspicious", self.gaps).values():
            self.assertNotEqual(v.verdict, "benign")

    def test_masked_stream_cannot_influence_any_view(self):
        archive = study.target_study.Capture()
        for event, _ in paired_data.generate_drive(301, "transfer", 1, observe_capture=archive):
            e = replace(event, v2x=())
            views = study.readouts(e, {"can": True, "v2x": None}, archive)
            self.assertEqual(set(views), set(audit.PROFILES))
            for view in views.values():
                self.assertIsNone(view["v2x"].raw)
                self.assertIsNone(view["v2x"].cleaned)


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.box = r.Inbox()
        self.unknown = r.Review("unknown", "missing_input", "missing_v2x")

    def test_bounded_grouping_without_sliding_deadline(self):
        a = self.box.route("a", 0, "1", self.unknown)
        self.assertEqual(a.events, ("1",))
        self.assertEqual(self.box.route("a", 18000, "2", self.unknown).events, ("1", "2"))
        self.assertEqual(self.box.route("a", 30001, "3", self.unknown).events, ("3",))
        self.box.route("a", 32000, "4", self.unknown)
        self.assertEqual(self.box.route("a", 33000, "5", self.unknown).events, ("3", "4", "5"))
        self.assertEqual(self.box.route("a", 34000, "6", self.unknown).events, ("6",))

    def test_separate_actor_issue_alert_and_closed_case(self):
        self.box.route("a", 0, "1", self.unknown)
        self.assertEqual(self.box.route("b", 1, "2", self.unknown).first_id, "2")
        other = replace(self.unknown, bundle="missing_can")
        self.assertEqual(self.box.route("a", 2, "3", other).first_id, "3")
        alarm = r.Review("suspicious", "paired_alert", "missing_v2x")
        self.assertEqual(self.box.route("a", 3, "4", alarm).events, ("4",))
        self.box.close("a", "missing_v2x", "1")
        self.assertEqual(self.box.route("a", 4, "5", self.unknown).first_id, "5")
        self.assertIsNone(self.box.route("a", 5, "6", r.Review("benign", "prior_clear")))

    def test_fail_closed_for_clock_and_identity_errors(self):
        self.box.route("a", 3, "1", self.unknown)
        for actor, t, e in [("a", 2, "3"), ("a", 3, "1"), ("", 3, "5")]:
            with self.assertRaises(ValueError):
                self.box.route(actor, t, e, self.unknown)
        with self.assertRaises(ValueError):
            r.Inbox(30001)

    def test_audit_does_not_lose_unknown_positives(self):
        cases = []
        for i in range(2):
            a = ["unknown", "missing_input", "0", "0"]
            rec = {
                "missing": ["v2x"],
                "actor": "a",
                "time": 6000 * i,
                "event_id": str(i),
                "reviews": {"early": {"prior": a, "checked": list(a)}},
                "hold_outcome": "blocked",
            }
            cases.append((rec, {"suspicious": bool(i), "cause": "case"}))
        stats = audit.stats(
            audit.count_drive(cases, "early", "checked", defaultdict(lambda: defaultdict(int)))
        )
        self.assertEqual(stats["missed"], 1)
        self.assertEqual(stats["review_events"], 2)
        self.assertEqual(stats["cases"], 1)
        self.assertEqual(stats["benign_only_cases"], 0)
        self.assertEqual(stats["positive_in_updates"], 1)
        cases[-1][0]["reviews"]["early"]["checked"][2] = None
        with self.assertRaises(ValueError):
            audit.count_drive(cases, "early", "checked", defaultdict(lambda: defaultdict(int)))


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.row = {"can": old.Layer(0.89, 0.02, False), "v2x": old.Layer(0, 0, False)}
        self.choices = dict.fromkeys(
            ("prior", "checked"), r.Review("unknown", "paired_uncertainty")
        )

    def test_limit_motion_only_to_reliable_samples(self):
        for scale in (None, 0.38):
            q = r.quality_check(self.row, {"can": scale, "v2x": 0.12}, self.choices)
            self.assertEqual(q.verdict, "unknown")
        q = r.quality_check(self.row, {"can": 0.18, "v2x": None}, self.choices)
        self.assertEqual(q.reason, "stable_motion")

    def test_roughness_uses_eligible_samples_only(self):
        event = next(paired_data.generate_drive(301, "holdout", 1))[0]
        old_scale = r.roughness(event, "can")
        self.assertGreater(old_scale, 0)
        future = replace(event.can[-1], seen_ms=event.tick_ms + 1, accel_cmps2=6000)
        self.assertEqual(old_scale, r.roughness(replace(event, can=(*event.can, future)), "can"))
        self.assertIsNone(r.roughness(replace(event, can=event.can[:10]), "can"))

    def test_lone_bad_record_cannot_cancel_agreeing_motion(self):
        choices = {
            "prior": r.Review("suspicious", "paired_alert"),
            "checked": r.Review("unknown", "isolated_sample"),
        }
        self.assertEqual(
            r.quality_check(self.row, {"can": 0.6, "v2x": 0.5}, choices).reason, "retained_alert"
        )
        self.assertEqual(r.quality_check(dict(self.row, v2x=None), {}, choices).verdict, "unknown")

    def test_weak_support_never_becomes_clearance(self):
        row = dict(self.row, can=old.Layer(0.28, 0.2, False))
        choices = dict(self.choices, checked=r.Review("suspicious", "sender_and_motion"))
        self.assertEqual(
            r.quality_check(row, {"can": 0.4, "v2x": 0.12}, choices).reason, "weak_support"
        )
        self.assertEqual(
            r.quality_check(row, {"can": 0.11, "v2x": 0.12}, choices).verdict, "suspicious"
        )
