"""Run with python -B studies/upgrade_lab/receiver/test_delivery.py."""
from io import StringIO
import unittest

if __package__:
    from .delivery import audit_receipts, run_receiver, export_evidence, verify_evidence
else:
    from delivery import audit_receipts, run_receiver, export_evidence, verify_evidence


class ReceiverTests(unittest.TestCase):
    plan = ["allow", "quarantine", "review", "allow"]

    def test_one_shot(self):
        self.assertEqual(run_receiver(iter(self.plan)), {
            "input": 4, "allowed": 2, "review": 1, "quarantined": 1,
            "delivered": 3, "unexpected_delivery": 0, "unexpected_loss": 0})

    def test_boundary(self):
        self.assertFalse(any(run_receiver([]).values()))
        self.assertEqual(run_receiver(["quarantine"] * 3)["delivered"], 0)
        self.assertEqual(run_receiver(["review"] * 3)["delivered"], 3)
        with self.assertRaises(ValueError):
            run_receiver(["allow", "unknown"])

    def test_discrepancies_do_not_cancel(self):
        r = audit_receipts(self.plan, [1, 1, 2])
        self.assertEqual(r["delivered"], 3)
        self.assertEqual(r["duplicates"], 1)
        self.assertEqual(r["blocked_delivery"], 1)
        self.assertEqual(r["unexpected_delivery"], 2)
        self.assertEqual(r["unexpected_loss"], 2)

    def test_invalid_ids(self):
        r = audit_receipts(self.plan, [True, 0, -1, 5, "1", 1, 3, 4])
        self.assertEqual(r["invalid_ids"], 5)
        self.assertEqual(r["unexpected_delivery"], 5)
        self.assertEqual(r["unexpected_loss"], 0)

    def test_order(self):
        r = audit_receipts(self.plan, [4, 1, 3])
        self.assertEqual(r["out_of_order"], 1)
        self.assertEqual(r["unexpected_delivery"] + r["unexpected_loss"], 0)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.a = run_receiver(["allow", "review"])
        self.b = run_receiver(["quarantine"])
        out = StringIO()
        self.pin = export_evidence([self.a, self.b, self.a], out)
        self.data = out.getvalue()
        self.lines = self.data.splitlines(True)

    def test_valid_and_empty(self):
        self.assertEqual(verify_evidence(StringIO(self.data), self.pin), "verified")
        empty = export_evidence([], StringIO())
        self.assertEqual(verify_evidence(StringIO(), empty), "verified")

    def test_unavailable(self):
        self.assertEqual(verify_evidence(None, self.pin), "missing")
        self.assertEqual(verify_evidence(self.lines[:2], self.pin), "missing")
        self.assertEqual(verify_evidence(self.lines[::2], self.pin), "missing")
        self.assertEqual(verify_evidence(self.lines, None), "unverified")

    def test_conflict_and_rewrite(self):
        changed = self.data.replace('"allowed": 1', '"allowed": 0', 1)
        self.assertEqual(verify_evidence(StringIO(changed), self.pin), "conflict")
        self.assertEqual(verify_evidence(self.lines * 2, self.pin), "conflict")
        self.assertEqual(verify_evidence(["invalid"], self.pin), "conflict")
        rewrite = StringIO()
        other = export_evidence([self.b, self.b, self.a], rewrite)
        self.assertNotEqual(other.head, self.pin.head)
        self.assertEqual(verify_evidence(StringIO(rewrite.getvalue()), self.pin), "conflict")

    def test_no_extra_fields(self):
        with self.assertRaises(ValueError):
            export_evidence([{**self.a, "sender_id": 100}], StringIO())


if __name__ == "__main__":
    unittest.main()
