import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import importlib.util
from verdicttrace import ghosttrace as gt, io


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.anchor = gt.seal(self.root, [{"case": str(i)} for i in range(4)])
        self.file = self.root/"records/0003.json"
        self.replica = self.root/"witness/copies/0003.json"
        self.receipt = self.root/"witness/receipt.json"

    def check(self):
        return gt.verify(self.root, **self.anchor)

    def test_intact(self):
        self.assertTrue(self.check()["ok"])
        self.assertEqual(gt.read_verified(self.root, **self.anchor)[2], {"case":"2"})

    def test_unknown_anchor(self):
        self.assertEqual(gt.verify(self.root)["anchor"],"unanchored")

    def test_altered_byte(self):
        self.file.write_bytes(b"changed")
        self.assertEqual(self.check()["counts"]["mismatch"],1)
        with self.assertRaises(ValueError):
            gt.read_verified(self.root, **self.anchor)

    def test_receipt_edit(self):
        self.receipt.write_bytes(b"{}")
        self.assertEqual(self.check()["anchor"], "receipt_mismatch")

    def test_invalid_sequence(self):
        data = json.loads(self.receipt.read_bytes())
        data["entries"][0],data["entries"][1] = data["entries"][1],data["entries"][0]
        io.write_json(self.receipt,data)
        audit = gt.verify(self.root, pin=gt.digest(self.receipt.read_bytes()))
        self.assertEqual(audit["anchor"],"invalid_chain")

    def test_witness_unavailable(self):
        self.receipt.unlink()
        self.assertEqual(self.check()["anchor"],"receipt_unavailable")

    def test_missing_primary_and_copy(self):
        self.file.unlink()
        self.assertEqual(self.check()["counts"]["recoverable"],1)
        self.replica.unlink()
        self.assertEqual(self.check()["counts"]["unavailable"],1)

    def test_replica_conflict(self):
        self.replica.write_text("different")
        self.assertFalse(self.check()["ok"])

    def test_extra_uncommitted_file(self):
        (self.root/"records/0005.json").write_text("extra")
        self.assertEqual(self.check()["extras"],["0005.json"])

    @unittest.skipUnless(importlib.util.find_spec("cryptography"),"optional signing dependency")
    def test_signed_witness(self):
        p = self.root/"signed"
        p.mkdir()
        anchor = gt.seal(p, [{"test":1}], signed=True, retain=False)
        self.assertTrue(gt.verify(p, public_key=anchor["public_key"])["ok"])
        (p/"witness/receipt.sig").write_bytes(b"changed")
        self.assertEqual(gt.verify(p, **anchor)["anchor"], "signature_invalid")


if __name__ == "__main__":
    unittest.main()
