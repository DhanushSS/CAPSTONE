import json
import unittest
from copy import deepcopy
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace import io
from verdicttrace.paired import (
    brief_worker,
    decide,
    paired_data,
    residual,
    single_review,
    single_view,
)
from verdicttrace.paired import dependence as dep
from verdicttrace.paired import single_study as study


def series():
    return [(t * 100, (t % 3 - 1) * 0.2, (t % 3 - 1) * 0.2) for t in range(30)]


def reviewed():
    return {
        "event_id": "event",
        "drive": "test",
        "tick_ms": 6120,
        "assessment": {"verdict": "suspicious", "action": "review", "score": 0.75},
        "signals": {"can": 0.6, "v2x": 0.75},
        "delivery": {"observed": "received"},
        "fleet": {"status": "local_only", "verdict": None, "independent": 2},
    }


class SensorEvidence(unittest.TestCase):
    def setUp(self):
        self.rec = {"signals": {"can": 0.7, "v2x": 0.1}, "assessment": {"verdict": "unknown"}}
        self.values = {s: {"tap": 0.01, "residual": 0.36, "warning": False} for s in decide.LAYERS}
        self.limits = {
            s: {"tap": {"threshold": 0.25}, "residual": {"threshold": 0.65}} for s in decide.LAYERS
        }

    def decision(self):
        return dep.decision(self.rec, self.values, self.limits)

    def test_too_short_or_constant(self):
        self.assertIsNone(dep.screen(series()[:9])["warning"])
        self.assertIsNone(dep.screen([(i * 100, 0.0, 1.0) for i in range(20)])["warning"])
        self.assertIsNone(dep.screen([(i * 501, x, y) for i, x, y in series()])["warning"])

    def test_copy_requires_positive_correlation(self):
        self.assertTrue(dep.screen(series())["warning"])
        self.assertFalse(dep.screen([(i, a, -b) for i, a, b in series()])["warning"])

    def test_alignment_excludes_future_and_foreign_observations(self):
        event, _ = next(paired_data.generate_drive(77, "holdout", 0))
        a = event.can[1]
        r = dep.Sample(a.actor, a.lane, a.tx_ms, a.seen_ms, 0.4)
        self.assertEqual(len(dep.aligned(event, "can", [r, r])), 1)
        for change in [
            {"actor": "other"},
            {"lane": 9},
            {"seen_ms": event.tick_ms + 1},
            {"seen_ms": a.tx_ms - 1},
            {"tx_ms": 2},
        ]:
            self.assertFalse(dep.aligned(event, "can", [replace(r, **change)]))
        self.assertFalse(dep.aligned(event, "can", [r, replace(r, value=0.75)]))

    def test_sensor_lead_never_auto_clears(self):
        self.assertTrue(self.decision()["sensor_lead"])
        self.assertEqual(self.decision()["verdict"], "unknown")
        self.values["can"]["warning"] = None
        self.assertFalse(self.decision()["sensor_lead"])

    def test_copy_on_other_layer_cannot_trigger_alert(self):
        self.values["v2x"]["warning"] = True
        self.assertEqual(self.decision()["verdict"], "unknown")
        self.values["can"]["warning"] = True
        result = self.decision()
        self.assertEqual(result["baseline"], "unknown")
        self.assertEqual(result["verdict"], "suspicious")
        self.assertFalse(result["sensor_lead"])

    def test_unmatched_pair_stays_unresolved(self):
        self.rec["signals"]["v2x"] = None
        self.values["can"].update(warning=True, tap=1.0)
        result = self.decision()
        self.assertEqual(result["reason"], "incomplete_pair")
        self.assertEqual(result["verdict"], "unknown")
        self.assertFalse(result["sensor_lead"])

    def test_sender_alert_cannot_be_overruled(self):
        self.values["v2x"]["tap"] = 0.5
        self.assertEqual(self.decision()["verdict"], "suspicious")

    def test_bias_changes_only_upstream_not_labels_or_receiver(self):
        first, second = residual.Recorder(), residual.Recorder()
        a = list(paired_data.generate_drive(80, "holdout", 0, observe_source=first))
        b = list(
            paired_data.generate_drive(80, "holdout", 0, observe_source=second, shared_bias=True)
        )
        self.assertEqual(a, b)
        self.assertNotEqual(first.samples, second.samples)
        for e, t in a:
            if not t["suspicious"]:
                self.assertEqual(first.samples[e.event_id], second.samples[e.event_id])

    def test_blind_projection_preserves_sender_features(self):
        source = residual.Recorder()
        for e, _ in paired_data.generate_drive(80, "holdout", 1, observe_source=source):
            x = {s: decide.extract(e, s) for s in decide.LAYERS}
            raw = source.samples[e.event_id]
            expected = residual.features(e, x, raw)
            for g, key in (("ordinary", "tap"), ("copy", "common")):
                inputs = study.select(raw, g)
                actual = dep.inspect(e, x, inputs)
                for s in decide.LAYERS:
                    self.assertNotIn("common", actual[s])
                    self.assertEqual(actual[s]["tap"], expected[s][key])
                    for r in inputs[s]:
                        self.assertEqual(
                            set(asdict(r)), {"actor", "lane", "tx_ms", "seen_ms", "value"}
                        )

    def test_projection_has_explicit_denominators(self):
        values = {
            "positives": 100,
            "negatives": 100,
            "tp": 90,
            "fp": 10,
            "tn": 80,
            "cleared_positive": 5,
        }
        out = study.projection(values, 0.01)
        self.assertEqual(out["true_per_10000"], 90)
        self.assertEqual(out["false_per_10000"], 990)
        self.assertEqual(out["review_per_10000"], 2075)
        self.assertEqual(out["precision"], round(90 / 1080, 6))


class ReviewedCases(unittest.TestCase):
    def test_readonly_projection_and_guard(self):
        r = reviewed()
        r.update(condition="concealed", cause="hidden", private_key="do-not-send")
        before = deepcopy(r)

        def ask(payload):
            text = json.dumps(payload)
            for field in ("concealed", "hidden", "do-not-send", "required", "event_id"):
                self.assertNotIn(field, text)
            return payload["choices"][0]

        report = single_review.make_review([r], ask)
        results = single_review.audit([r], report)
        self.assertEqual(results["stats"]["overrides"], 1)
        self.assertEqual(results["reviews"][0]["route"], "C")
        self.assertEqual(r, before)
        report["choices"][0]["question"] = "Unapproved suggestion"
        with self.assertRaises(ValueError):
            single_review.audit([r], report)

    def test_no_model_no_claim(self):
        r = reviewed()
        saved = single_review.make_review([r])
        result = single_review.audit([r], saved)
        self.assertIsNone(result["model"])
        self.assertNotIn("proposed", result["stats"])
        self.assertIsNone(result["reviews"][0]["proposed"])
        saved["choices"][0]["route"] = "A"
        with self.assertRaises(ValueError):
            single_review.audit([r], saved)

    def test_abstention_does_not_imply_missing_vote(self):
        facts = {
            "delivery": "received",
            "verdict": "unknown",
            "missing_signal": True,
            "fleet": "local_only",
            "conflict": False,
        }
        final = brief_worker.issue_prompt(facts).split("Issue:")[-1]
        self.assertIn("Signals incomplete", final)
        self.assertNotIn("Fleet", final)

    def test_local_restart_and_rejection_of_changes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "study").mkdir()
            io.write_rows(
                root / "study" / "cases.jsonl", [reviewed(), dict(reviewed(), event_id="event2")]
            )
            anchors = single_review.seal(root)
            self.assertNotEqual(anchors["primary"]["key"], anchors["replica"]["key"])
            self.assertEqual(len(single_review.checked(root, anchors)), 2)
            with self.assertRaises(ValueError):
                single_review.checked(root, dict(anchors, replica=anchors["primary"]))
            file = root / "replica" / "outbox" / "000002.data"
            file.write_bytes(io.canonical(dict(reviewed(), tick_ms=17)))
            with self.assertRaises(ValueError):
                single_review.checked(root, anchors)

    def test_reject_changed_study(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "study").mkdir()
            io.write_rows(
                root / "study" / "cases.jsonl", [reviewed(), dict(reviewed(), event_id="event2")]
            )
            anchors = single_review.seal(root)
            (root / "study" / "extra.csv").write_text("extra")
            with self.assertRaises(ValueError):
                single_review.checked(root, anchors)

    def test_page_escapes_script_termination(self):
        rendered = single_view.render({"t": "</script><img>"})
        self.assertNotIn(b"</script><img>", rendered)
        self.assertNotIn(b"@@PAYLOAD@@", rendered)
