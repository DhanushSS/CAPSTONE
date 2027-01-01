"""Offline only. The remote transport is replaced by pipes or a local subprocess."""

import json
import sys
import unittest
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from verdicttrace.io import canonical
from verdicttrace.lab import vault
from verdicttrace.paired import witness


class Transport(unittest.TestCase):
    def test_invalid_alias_or_pin_launches_nothing(self):
        with patch.object(witness.subprocess, "Popen") as process:
            for host in [
                "",
                "-p",
                "../host",
                "host\n",
                "a@b",
                "x;y",
                "x y",
                "host.example",
                "a" * 64,
                None,
            ]:
                with self.subTest(host=host), self.assertRaises(ValueError):
                    witness._SSH(host, "a" * 64)
            for key in [None, "a", "x" * 64, "0" * 64 + "\n"]:
                with self.assertRaises(ValueError):
                    witness._SSH("lab", key)
            process.assert_not_called()

    def test_explicit_ssh_args_and_wrong_pin_no_payload(self):
        with TemporaryDirectory() as d, patch.object(witness.subprocess, "Popen") as process:
            worker = process.return_value
            worker.stdout = BytesIO(canonical({"pid": 15, "public_key": "0" * 64}) + b"\n")
            worker.stdin.closed = False
            with self.assertRaisesRegex(ValueError, "unrecognized witness key"):
                witness.seal(Path(d) / "run", [{"id": 1}], host="mac-2", pin="a" * 64)
            worker.stdin.write.assert_not_called()
            worker.stdin.close.assert_called_once()
            args, kwargs = process.call_args
            self.assertEqual(args[0][-2:], ["mac-2", witness._REMOTE])
            self.assertEqual(args[0][:2], ["ssh", "-T"])
            self.assertIn("-oBatchMode=yes", args[0])
            self.assertIn("-oStrictHostKeyChecking=yes", args[0])
            self.assertFalse(kwargs.get("shell", False))
            self.assertFalse((Path(d) / "run/anchor.json").exists())

    def test_no_unpinned_connection(self):
        with TemporaryDirectory() as d, patch.object(witness.subprocess, "Popen") as process:
            path = Path(d) / "run"
            with self.assertRaises(ValueError):
                witness.seal(path, [{"a": 1}], host="mac2")
            with self.assertRaises(ValueError):
                witness.seal(path, [{"a": 1}], pin="0" * 64)
            self.assertFalse(path.exists())
            process.assert_not_called()


@unittest.skipUnless(find_spec("cryptography"), "cryptography required for signing")
class WitnessRoundTrip(unittest.TestCase):
    def setUp(self):
        self.rows = [{"i": 1, "labels": ["one", "two"]}, {"i": 2}, {"i": 3, "x": None}]

    def test_local_round_trip_fresh_only_and_explicit_trust(self):
        with TemporaryDirectory() as d:
            folder = Path(d) / "run"
            result = witness.seal(folder, self.rows)
            self.assertEqual(result["transport"], "local-process")
            anchor = result["anchor"]
            self.assertEqual(anchor["count"], len(self.rows))
            self.assertEqual(json.loads((folder / "anchor.json").read_bytes()), anchor)
            self.assertFalse(list(folder.rglob("*.key")))
            self.assertFalse(list(folder.rglob("*.sqlite")))
            with self.assertRaises(FileExistsError):
                witness.seal(folder, self.rows)
            with self.assertRaises(ValueError):
                witness.open_verified(folder, None)
            (folder / "anchor.json").unlink()
            with patch.object(witness.subprocess, "Popen") as process:
                self.assertEqual(witness.open_verified(folder, anchor), self.rows)
                process.assert_not_called()
            with self.assertRaises(ValueError):
                witness.open_verified(folder, dict(anchor, tip="0" * 64))

    def test_changed_receipt_record_and_missing_record(self):
        with TemporaryDirectory() as d:
            folder = Path(d) / "run"
            anchor = witness.seal(folder, self.rows)["anchor"]
            box = vault.Outbox(folder / "outbox", anchor["key"])
            for ext in ("data", "entry", "receipt"):
                with self.subTest(ext=ext):
                    path = box.file(2, ext)
                    raw = path.read_bytes()
                    path.write_bytes(raw + b" ")
                    with self.assertRaises(ValueError):
                        witness.open_verified(folder, anchor)
                    path.write_bytes(raw)
            signed = box.file(2, "receipt")
            old = signed.read_bytes()
            signed.write_bytes(canonical(dict(json.loads(old), signature="0" * 128)))
            with self.assertRaisesRegex(ValueError, "signature failed"):
                witness.open_verified(folder, anchor)
            signed.write_bytes(old)
            # Even a locally self-consistent replacement must fail signed verification.
            modified = canonical({"i": 7})
            box.file(2, "data").write_bytes(modified)
            box.file(2, "entry").write_bytes(
                canonical({"retain": True, "digest": vault.digest(modified)})
            )
            with self.assertRaisesRegex(ValueError, "content differs"):
                witness.open_verified(folder, anchor)
            box.file(3, "data").unlink()
            with self.assertRaises(ValueError):
                witness.open_verified(folder, anchor)

    def test_lost_ack_reconnect_and_verify_exactly_once(self):
        with TemporaryDirectory() as d:
            folder, store = Path(d) / "run", Path(d) / "test-signer"
            with vault.Witness(store) as signer:
                pin = signer.key
            expected = witness.queue(folder, self.rows, pin)
            self.assertEqual(len(list((folder / "outbox").glob("*.data"))), 3)
            self.assertFalse((folder / "anchor.json").exists())
            # Lose the second acknowledgement after the signer commits it.
            first = vault.Witness(store, pin)
            append = first.append

            def interrupted(seq, *args):
                result = append(seq, *args)
                if seq == 2:
                    raise ConnectionError("lost acknowledgement")
                return result

            with (
                patch.object(first, "append", side_effect=interrupted),
                patch.object(witness, "_SSH", return_value=first),
                self.assertRaises(ConnectionError),
            ):
                witness.relay(folder, expected, host="test-only")
            self.assertFalse((folder / "anchor.json").exists())
            self.assertEqual(len(list((folder / "outbox").glob("*.receipt"))), 1)

            # Mock the ssh executable with the real local worker, including the pin handshake.
            original = witness.subprocess.Popen

            def replace_ssh(command, **kwargs):
                self.assertEqual(command[-2], "test-only")
                return original(
                    [
                        sys.executable,
                        "-I",
                        str(Path(vault.__file__).with_name("vault_worker.py")),
                        str(store),
                    ],
                    **kwargs,
                )

            with patch.object(witness.subprocess, "Popen", side_effect=replace_ssh):
                anchor = witness.relay(folder, expected, host="test-only")["anchor"]
                self.assertEqual(
                    witness.relay(folder, expected, host="test-only")["anchor"], anchor
                )
            self.assertEqual(witness.open_verified(folder, anchor), self.rows)
            with vault.Witness(store, pin) as signer:
                self.assertIsNone(signer.request("read", 4)["record"])

    def test_truncated_pending_queue_cannot_be_sealed(self):
        with TemporaryDirectory() as d, vault.Witness(Path(d) / "signer") as signer:
            folder = Path(d) / "run"
            expected = witness.queue(folder, self.rows, signer.key)
            for item in (folder / "outbox").glob("000003.*"):
                item.unlink()
            with self.assertRaises(ValueError):
                witness._push(folder, expected, signer, "local-process")
            self.assertIsNone(signer.request("read", 1)["record"])
