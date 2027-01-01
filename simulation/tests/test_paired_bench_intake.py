"""Independent-clock intake checks use generated files only."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from verdicttrace import io
from verdicttrace.paired import bench_intake as audit


class TestBenchIntake(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "fixture"
        audit.fixture(self.root)
        self.markers = self.root / "anchors.jsonl"
        self.radio = self.root / "v2x.jsonl"

    def update(self, path, index, **kwargs):
        rows = list(io.read_rows(path))
        rows[index].update(kwargs)
        io.write_rows(path, rows)

    def test_fixture_read_only_and_deterministic(self):
        before = {f.name: f.read_bytes() for f in self.root.iterdir()}
        report = audit.audit(self.root)
        self.assertEqual(report["status"], "aligned")
        self.assertFalse(report["provenance_verified"])
        self.assertEqual(report["declared_origin"], "synthetic_fixture")
        self.assertEqual(report["combined_guard_ms"], 7)
        self.assertEqual(report["matched_pairs"], 30)
        self.assertEqual(report["p95_skew_ms"], 4)
        self.assertEqual(report["v2x_coverage"], 1)
        self.assertEqual(report, audit.audit(self.root))
        self.assertEqual(before, {f.name: f.read_bytes() for f in self.root.iterdir()})

    def test_hardware_declaration_does_not_verify_origin(self):
        self.update(self.root / "capture.json", 0, origin="esp32_lab_with_simulated_v2x")
        self.assertFalse(audit.audit(self.root)["provenance_verified"])

    def test_missing_radio_is_unresolved(self):
        self.radio.write_bytes(b"")
        report = audit.audit(self.root)
        self.assertEqual(report["status"], "review")
        self.assertIsNone(report["v2x_coverage"])
        self.assertIsNone(report["p95_skew_ms"])
        self.assertIn("v2x_incomplete", report["issues"])

    def test_clock_validation_rejects_bad_holdout(self):
        self.update(self.markers, 1, reference_ms=13012)
        report = audit.audit(self.root)
        self.assertIn("clock_uncertainty", report["issues"])
        self.assertEqual(report["matched_pairs"], 0)
        self.assertEqual(report["clocks"]["can"]["drift_ppm"], 0)

    def test_clock_drift_with_good_middle_check(self):
        self.update(self.markers, 4, reference_ms=13514)
        self.update(self.markers, 5, reference_ms=17028)
        report = audit.audit(self.root)
        self.assertIn("v2x_clock_drift", report["issues"])
        self.assertAlmostEqual(report["clocks"]["v2x"]["drift_ppm"], 4000)

    def test_long_gap_rejected(self):
        self.update(self.markers, 1, reference_ms=11000, device_ms=2000)
        self.assertIn("can_weak_anchors", audit.audit(self.root)["issues"])

    def test_extrapolation_in_arrival_rejected(self):
        self.update(self.radio, -1, seen_ms=9001)
        with self.assertRaisesRegex(ValueError, "outside clock anchors"):
            audit.audit(self.root)

    def test_clock_markers_require_separate_increasing_checks(self):
        self.update(self.markers, 1, device_ms=1000)
        with self.assertRaisesRegex(ValueError, "increase"):
            audit.audit(self.root)
        io.write_rows(self.markers, list(io.read_rows(self.markers))[1:])
        with self.assertRaisesRegex(ValueError, "three markers"):
            audit.audit(self.root)

    def test_unregistered_or_reused_clock(self):
        capture = self.root / "capture.json"
        self.update(capture, 0, can_clock="unknown")
        with self.assertRaisesRegex(ValueError, "unregistered"):
            audit.audit(self.root)
        self.update(capture, 0, can_clock="sim")
        with self.assertRaisesRegex(ValueError, "distinct"):
            audit.audit(self.root)

    def test_marker_type_and_unknown_labels(self):
        self.update(self.markers, 0, uncertainty_ms=True)
        with self.assertRaises(ValueError):
            audit.audit(self.root)
        self.update(self.markers, 0, uncertainty_ms=1)
        self.update(self.radio, 0, cause="label")
        with self.assertRaises(ValueError):
            audit.audit(self.root)

    def test_mixed_context_never_pairs(self):
        for key, value in (("actor", "other"), ("lane", 2)):
            with self.subTest(key=key):
                rows = list(io.read_rows(self.radio))
                rows[0].update(actor="simulated", lane=1)
                rows[0][key] = value
                io.write_rows(self.radio, rows)
                report = audit.audit(self.root)
                self.assertIn("identity_mismatch", report["issues"])
                self.assertEqual(report["matched_pairs"], 0)

    def test_duplicate_timestamp_rejected_across_cases(self):
        rows = list(io.read_rows(self.radio))
        rows.append({**rows[0], "case": "different"})
        io.write_rows(self.radio, rows)
        with self.assertRaisesRegex(ValueError, "duplicate sample"):
            audit.audit(self.root)

    def test_neither_stream_can_be_reused_and_guard_matters(self):
        self.assertEqual(audit._pair([100], [133], 7), [33])
        self.assertEqual(audit._pair([100], [134], 7), [])
        self.assertEqual(audit._pair([100, 145], [100], 7), [])
        self.assertEqual(audit._pair([100], [100, 145], 7), [])

    def test_cli_status_codes(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, "-B", "-m", "verdicttrace.paired.bench_intake", *args],
                cwd=Path(__file__).resolve().parents[1],
                check=False,
                capture_output=True,
                timeout=15,
            )

        result = run("--self-test")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), audit.audit(self.root))
        self.radio.write_bytes(b"")
        self.assertEqual(run(self.root).returncode, 1)
        self.radio.unlink()
        self.assertEqual(run(self.root).returncode, 2)
