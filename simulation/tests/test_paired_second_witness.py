"""New signer, same records. No live SSH or network use in these tests."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from verdicttrace import io
from verdicttrace.lab import vault
from verdicttrace.paired import pipeline, witness
from verdicttrace.paired import second_witness as sw


class SecondWitness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = TemporaryDirectory()
        cls.addClassCleanup(data.cleanup)
        cls.source = Path(data.name) / "run"
        cls.checkpoint = Path(data.name) / "run.checkpoint.json"
        cls.original = pipeline.run(cls.source, quick=True)
        cls.first = json.loads(cls.checkpoint.read_bytes())

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.queue = self.base / "queue"
        self.ticket = self.base / "queue.ticket.json"
        self.anchor = self.base / "queue.checkpoint.json"
        self.store = self.base / "private"
        self.args = (self.source, self.queue, self.checkpoint)
        # Any unplanned SSH transport, even in a failing test, must stop before launch.
        block = patch.object(witness, "_SSH", side_effect=AssertionError("unexpected SSH"))
        block.start()
        self.addCleanup(block.stop)

    def test_local_lost_receipt_then_detached_verification(self):
        res = sw.local(*self.args, self.store, stop=5)
        self.assertEqual(res["prior_receipts"], 4)
        self.assertEqual(res["simulated_lost_ack"], 5)
        self.assertEqual(res["matching_events"], self.original["records"])
        self.assertEqual(res["matching_records"], self.original["receipts"])
        self.assertNotEqual(res["source_tip"], res["second_tip"])
        self.assertFalse(list(self.queue.rglob("*.key")))
        self.assertTrue((self.store / "witness.key").is_file())
        original = self.anchor.read_bytes()
        replay = sw.local(*self.args, self.store, resume=True)
        self.assertEqual(replay["prior_receipts"], self.original["receipts"])
        self.assertEqual(original, self.anchor.read_bytes())
        self.assertTrue((self.store / "ledger.sqlite").is_file())
        with self.assertRaises(FileExistsError):
            sw.local(*self.args, self.store)
        with self.assertRaises(ValueError):
            sw.verify(*self.args, self.queue / "anchor.json")
        (self.queue / "anchor.json").unlink()
        self.ticket.unlink()
        with patch.object(
            vault, "Witness", side_effect=AssertionError("offline check opened signer")
        ):
            self.assertEqual(sw.verify(*self.args, self.anchor)["status"], "verified")
        receipt = self.queue / "outbox/000002.receipt"
        receipt.unlink()
        with self.assertRaises(ValueError):
            sw.verify(*self.args, self.anchor)

    def test_resume_from_partial_queue_after_real_worker_closed(self):
        with vault.Witness(self.store) as signer:
            records = witness.open_verified(self.source / "evidence", self.first)
            ticket = witness.queue(self.queue, records, signer.key)
            io.write_json(
                self.ticket,
                {"source": self.first, "transport": "local-rehearsal", "expected": ticket},
            )
            signer.append(1, vault.START, io.canonical(records[0]))
        self.assertFalse(self.anchor.exists())
        result = sw.local(*self.args, self.store, resume=True)
        self.assertEqual(result["prior_receipts"], 0)
        self.assertEqual(sw.verify(*self.args, self.anchor)["matching_records"], len(records))

    def test_original_verification_precedes_queue(self):
        bad = self.base / "bad"
        shutil.copytree(self.source, bad)
        (bad / "metrics.json").write_text("{}")
        with self.assertRaises(ValueError):
            sw.remote(bad, self.queue, self.checkpoint, "a" * 64)
        with self.assertRaises(ValueError):
            sw.local(self.source, self.queue, self.source / "evidence/anchor.json", self.store)
        with self.assertRaisesRegex(ValueError, "distinct"):
            sw.remote(*self.args, self.first["key"])
        with self.assertRaises(ValueError):
            sw.local(*self.args, self.queue / "secret")
        self.assertFalse(
            any(p.exists() for p in (self.queue, self.ticket, self.anchor, self.store))
        )

    def test_different_valid_signed_batch_is_rejected(self):
        rows = witness.open_verified(self.source / "evidence", self.first)
        rows[-1], rows[-2] = rows[-2], rows[-1]
        other = witness.seal(self.queue, rows)
        io.write_json(self.anchor, other["anchor"])
        with self.assertRaisesRegex(ValueError, "different signed payloads"):
            sw.verify(*self.args, self.anchor)

    def test_preflight_refuses_invalid_or_unauthorized_transfer(self):
        pin = "a" * 64
        self.assertEqual(sw.remote(*self.args, pin)["status"], "pending")
        self.assertFalse(self.anchor.exists())
        options = {"alias": "demo", "authorize": True}
        with (
            patch.object(witness, "relay") as send,
            patch.object(Path, "home", return_value=self.base),
        ):
            (self.base / ".ssh").mkdir()
            (self.base / ".ssh/config").write_text("Host *\n HostName other\n")
            with self.assertRaisesRegex(ValueError, "explicit Host alias"):
                sw.remote(*self.args, pin, **options)
            with self.assertRaisesRegex(ValueError, "authorization"):
                sw.remote(*self.args, pin, alias="demo")
            with self.assertRaisesRegex(ValueError, "ticket differs"):
                sw.remote(*self.args, "b" * 64, **options)
            (self.queue / "outbox/000004.data").write_text("{}")
            with self.assertRaises(ValueError):
                sw.remote(*self.args, pin, **options)
            send.assert_not_called()
        self.assertFalse(self.anchor.exists())

    def test_remote_command_rehearsal_substitutes_local_worker(self):
        with vault.Witness(self.store) as worker:
            pin = worker.key
        sw.remote(*self.args, pin)
        opts = {"alias": "demo", "authorize": True}
        (self.base / ".ssh").mkdir()
        (self.base / ".ssh/config").write_text("Host demo\n    HostName witness.invalid\n")
        with (
            patch.object(Path, "home", return_value=self.base),
            patch.object(
                witness, "_SSH", side_effect=lambda alias, key: vault.Witness(self.store, key)
            ) as local,
        ):
            transfer = sw.remote(*self.args, pin, **opts)
            local.assert_called_once_with("demo", pin)
            retry = sw.remote(*self.args, pin, **opts)
        self.assertEqual(transfer, retry)
        self.assertTrue(sw.verify(*self.args, self.anchor)["distinct_public_keys"])
