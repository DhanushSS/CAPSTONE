"""Synthetic Ed25519 corroboration controls for the paired lab."""

import importlib.util
import json
import unittest
from dataclasses import replace

from verdicttrace.paired import fleet


@unittest.skipUnless(importlib.util.find_spec("cryptography"), "requires cryptography")
class PairedFleetTests(unittest.TestCase):
    def setUp(self):
        self.peers = fleet.Observers()
        self.sources = dict(zip(fleet.SLOTS, "1234"))
        self.votes = [self.issue(m) for m in fleet.SLOTS]

    def issue(self, m, value=True, **kw):
        return self.peers.issue(m, "e", fleet.TASK, value, **kw)

    def resolve(self, votes):
        return fleet.corroborate("e", self.peers.epoch, self.peers.book, self.sources, votes)

    def test_event_task_epoch_and_payload_bound(self):
        v = self.votes[2]
        for vote, why in [
            (replace(v, supports=False), "invalid"),
            (replace(v, member="D"), "invalid"),
            (self.peers.issue("C", "other", fleet.TASK, True), "context"),
            (self.peers.issue("C", "e", "other", True), "context"),
            (self.issue("guest"), "unregistered"),
        ]:
            with self.subTest(vote=vote):
                result = self.resolve(self.votes[:2] + [vote])
                self.assertEqual(result["status"], "local_only")
                self.assertEqual(result["excluded"], {why: 1})
        result = fleet.corroborate("e", "new-epoch", self.peers.book, self.sources, self.votes)
        self.assertEqual(result["excluded"], {"context": 4})

    def test_deadlines(self):
        for t, arrival, ok in [
            (970, 1040, True),
            (969, 1010, False),
            (1001, 1010, False),
            (1000, 999, False),
            (1000, 1041, False),
            (1000, 1000, True),
        ]:
            result = self.resolve(self.votes[:2] + [self.issue("C", t=t, arrival=arrival)])
            self.assertEqual(result["verdict"], "suspicious" if ok else None)

    def test_duplicates_cannot_vote_twice(self):
        result = self.resolve(self.votes[:2] * 3)
        self.assertEqual(result["independent"], 2)
        self.assertEqual(result["excluded"], {"duplicate": 4})
        self.assertIsNone(result["verdict"])

    def test_equivocation_veto_and_order(self):
        votes = self.votes + [self.issue("D", False)]
        r = self.resolve(votes)
        self.assertEqual(r, self.resolve(votes[::-1]))
        self.assertEqual(r["reason"], "equivocation")
        self.assertEqual(r["equivocating"], ["D"])
        self.assertIsNone(r["verdict"])
        self.assertEqual(
            self.resolve(self.votes + [self.issue("D", False, arrival=1041)])["verdict"],
            "suspicious",
        )

    def test_source_conflict_and_split(self):
        votes = self.votes[:2] + [self.issue("C", False), self.issue("D", False)]
        self.assertEqual(self.resolve(votes)["reason"], "split_vote")
        self.sources["B"] = self.sources["A"]
        self.assertEqual(self.resolve(self.votes)["independent"], 3)
        r = self.resolve(self.votes[1:] + [self.issue("A", False)])
        self.assertEqual(r["reason"], "source_conflict")
        self.assertEqual(r["identity_verdict"], "suspicious")
        self.assertEqual(r["independent"], 2)
        self.assertIsNone(r["verdict"])

    def test_reject_incomplete_registry_or_reused_key(self):
        self.sources.pop("C")
        with self.assertRaises(ValueError):
            self.resolve(self.votes)
        self.sources["C"] = "3"
        self.peers.book["B"] = self.peers.book["A"]
        with self.assertRaises(ValueError):
            self.resolve(self.votes)

    def test_scenarios(self):
        for label in fleet.LABELS:
            for scene in fleet.SCENARIOS:
                r = fleet.demo("e", label, scene)
                expected = {
                    "honest": label,
                    "minority": label,
                    "shared_error": next(x for x in fleet.LABELS if x != label),
                }
                self.assertEqual(r["verdict"], expected.get(scene))
                self.assertEqual(r["status"], "corroborated" if scene in expected else "local_only")
        with self.assertRaises(ValueError):
            fleet.demo("e", "unknown", "honest")
        with self.assertRaises(ValueError):
            fleet.demo("e", "benign", "unknown")

    def test_study(self):
        r = fleet.run_study()
        self.assertEqual(json.loads(json.dumps(r)), fleet.run_study())
        self.assertEqual(r["cases"], 12)
        self.assertEqual(r["identity"], {"correct": 6, "wrong": 4, "local_only": 2})
        self.assertEqual(r["domains"], {"correct": 4, "wrong": 2, "local_only": 6})


if __name__ == "__main__":
    unittest.main()
