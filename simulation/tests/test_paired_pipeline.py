"""Full local batch, replay, trust boundaries and benchmark denominators."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from verdicttrace import io
from verdicttrace.paired import experiment, investigate, pipeline, witness


class PairedLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name) / "fixture"
        cls.checkpoint = cls.folder.with_name("fixture.checkpoint.json")
        cls.result = pipeline.run(cls.folder, seed=51, quick=True)
        cls.anchor = json.loads(cls.checkpoint.read_bytes())

    def test_reproduce(self):
        stats = pipeline.verify(self.folder, self.checkpoint, replay=True)
        self.assertTrue(stats["replayed"])
        self.assertEqual(stats["records"], 80)
        self.assertEqual(stats["receipts"], 81)
        self.assertEqual(stats["selected"], 10)
        self.assertEqual(stats["citations"], stats["verified_citations"])
        self.assertFalse(list(self.folder.rglob("*.key")))
        self.assertFalse(list(self.folder.rglob("*.sqlite")))
        self.assertNotIn(b"@@DATA@@", (self.folder / "index.html").read_bytes())

    def test_no_overwrite_or_self_trust(self):
        with self.assertRaises(FileExistsError):
            pipeline.run(self.folder, quick=True)
        with self.assertRaisesRegex(ValueError, "separately retained"):
            pipeline.verify(self.folder, self.folder / "evidence" / "anchor.json")

    def test_altered_input_or_output_rejected(self):
        for name in (
            "data/train/can.csv",
            "data/holdout/truth.jsonl",
            "metrics.json",
            "controls.json",
            "predictions.jsonl",
            "model.json",
            "index.html",
        ):
            with self.subTest(file=name):
                p = self.folder / name
                original = p.read_bytes()
                try:
                    p.write_bytes(original + b" ")
                    with self.assertRaises(ValueError):
                        pipeline.verify(self.folder, self.checkpoint)
                finally:
                    p.write_bytes(original)

    def test_missing_receipt_stops_investigation(self):
        f = self.folder / "evidence/outbox/000002.receipt"
        saved = f.read_bytes()
        try:
            f.unlink()
            with patch.object(investigate, "verify") as review:
                with self.assertRaises((ValueError, OSError)):
                    pipeline.verify(self.folder, self.checkpoint)
                review.assert_not_called()
        finally:
            f.write_bytes(saved)

    def test_edits_to_report_rejected_even_if_canonical(self):
        p = self.folder / "investigation.json"
        raw = p.read_bytes()
        report = json.loads(raw)
        try:
            report["cases"][0]["summary"] = "Fictional conclusion."
            io.write_json(p, report)
            with self.assertRaises(ValueError):
                pipeline.verify(self.folder, self.checkpoint)
            io.write_json(
                p,
                investigate.run(
                    witness.open_verified(self.folder / "evidence", self.anchor)[1:], limit=0
                ),
            )
            with self.assertRaisesRegex(ValueError, "budget"):
                pipeline.verify(self.folder, self.checkpoint)
        finally:
            p.write_bytes(raw)

    def test_labels_absent_and_voting_never_overrides(self):
        rows = list(io.read_rows(self.folder / "predictions.jsonl"))
        evidence = witness.open_verified(self.folder / "evidence", self.anchor)[1:]
        for row, entry in zip(rows, evidence, strict=True):
            self.assertFalse(set(row) & {"truth", "cause", "layers", "suspicious", "split"})
            self.assertEqual(row, {k: v for k, v in entry.items() if k != "fleet"})
            self.assertEqual(row["intent"], "unresolved")
            if entry["assessment"]["verdict"] == "unknown":
                self.assertEqual(entry["fleet"]["independent"], 0)
                self.assertIsNone(entry["fleet"]["verdict"])
            self.assertEqual(entry["delivery"]["requested"], "ALLOW")
        dirty = deepcopy(evidence)
        dirty[0]["free_text"] = "untrusted note"
        dirty[1]["assessment"]["label"] = "untrusted note"
        self.assertNotIn(b"untrusted note", io.canonical(investigate.projection(dirty)))
        self.assertEqual(
            pipeline._inspect(dirty), json.loads((self.folder / "investigation.json").read_bytes())
        )

    def test_event_trace_binding(self):
        rows = list(io.read_rows(self.folder / "predictions.jsonl"))
        one, two = (
            next(x for x in rows if x["delivery"]["observed"] == v) for v in ("unknown", "received")
        )
        for k in ("trace", "observed"):
            one["delivery"][k] = two["delivery"][k]
        with self.assertRaisesRegex(ValueError, "observer mismatch"):
            experiment.receiver([(one, {"suspicious": False})], "delivery")

    def test_channel_loss_never_earns_stop_credit(self):
        for mode, hold, expected in (
            ("normal", True, "blocked"),
            ("loss", False, "lost"),
            ("unobserved", True, "unknown"),
            ("bypass", True, "received"),
            ("late", False, "late"),
        ):
            self.assertEqual(experiment.observe("case", hold, mode)["observed"], expected)

    def test_positive_unknown_counts_as_miss(self):
        pairs = [
            ({"assessment": {"verdict": v}}, {"suspicious": pos})
            for pos, v in [
                (True, "suspicious"),
                (True, "unknown"),
                (False, "benign"),
                (False, "unknown"),
            ]
        ]
        stats = experiment.score(pairs, "selective")
        self.assertEqual(stats["missed"], 1)
        self.assertEqual(stats["decision_error"], 0.0)
        self.assertEqual(stats["coverage"], 0.5)
        self.assertEqual(stats["recall"], 0.5)
        self.assertEqual(stats["review_rate"], 0.75)

    def test_split_accounting(self):
        metrics = json.loads((self.folder / "metrics.json").read_bytes())
        for summary in metrics["splits"].values():
            self.assertTrue(summary["twin"]["identical_output"])
            for p in summary["policies"].values():
                self.assertEqual(p["n"], 40)
                self.assertEqual(p["tp"] + p["missed"], 16)
                self.assertEqual(p["fp"] + p["tn"] + p["unknown_negative"], 24)
            for table in summary["receiver"].values():
                self.assertEqual(sum(table["benign"].values()), 24)
                self.assertEqual(sum(table["suspicious"].values()), 16)
            self.assertEqual(summary["by_cause"]["radio_outage"]["unknown"], 4)
            self.assertEqual(summary["by_cause"]["unrelated_actor"]["unknown"], 4)

    def test_rank_audit_matches_signed_cases(self):
        evidence = witness.open_verified(self.folder / "evidence", self.anchor)[1:]
        orders = experiment.queue_order(evidence)
        actual = json.loads((self.folder / "investigation.json").read_bytes())["cases"]
        self.assertEqual(
            [c["event_id"] for c in actual], [r["event_id"] for r in orders["timing"][:10]]
        )
        self.assertTrue(
            all(r["assessment"]["action"] == "review" for rows in orders.values() for r in rows)
        )
        labels = {}
        for split in experiment.EVALUATIONS:
            labels.update(
                {
                    x["event_id"]: x
                    for x in io.read_rows(self.folder / "data" / split / "truth.jsonl")
                }
            )
        expected = json.loads((self.folder / "metrics.json").read_bytes())["queue"]
        self.assertEqual(experiment.queue_scores(orders, labels), expected)
        self.assertEqual(
            {k: len(v) for k, v in orders.items()},
            {k: self.result["candidate_cases"] for k in expected},
        )

    def test_invalid_layer_score_refused(self):
        row = witness.open_verified(self.folder / "evidence", self.anchor)[1]
        row["signals"]["can"] = 1.2
        with self.assertRaises(ValueError):
            investigate.projection([row])
