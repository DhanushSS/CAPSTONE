"""Executable review questions. All fixtures live in temporary directories."""
import csv
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from verdicttrace import io, policy, fixtures, endpoint, metrics, pipeline, ghosttrace


class Lab(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = self.root/"inputs"
        fixtures.build(self.inputs, 1)
        self.can = io.read_can(self.inputs/"can.csv")
        self.radio = io.read_v2x(self.inputs/"v2x.jsonl")
        self.ids = {x["family"]: x["case"] for x in io.read_rows(self.inputs/"truth.jsonl")}

    def sample(self, name="genuine"):
        k = self.ids[name]
        return self.can[k], self.radio[k]


class TestAdapters(Lab):
    def test_wire_units_and_packing(self):
        c, v = self.sample()
        self.assertEqual(len(c), 3)
        self.assertEqual(c[-1].accel_cmps2, v[-1].accel_cmps2)
        self.assertLess(c[-1].accel_cmps2, 0)
        self.assertEqual(c[-1].tx_ms, 1000)

    def test_label_is_rejected(self):
        first = next(io.read_rows(self.inputs/"v2x.jsonl"))
        io.write_rows(self.root/"bad", [dict(first, attacker=0)])
        with self.assertRaises(ValueError):
            io.read_v2x(self.root/"bad")

    def test_wrong_can_schema(self):
        p = self.inputs/"can.csv"
        p.write_text(p.read_text().replace("data", "data,truth", 1))
        with self.assertRaises(ValueError):
            io.read_can(p)

    def test_bad_hex_and_length(self):
        p = self.inputs/"can.csv"
        header, line = p.read_text().splitlines()[:2]
        for payload in ["1234", "G"*16]:
            p.write_text(header + "\n" + line.rsplit(",", 1)[0] + "," + payload + "\n")
            with self.assertRaises(ValueError):
                io.read_can(p)

    def test_bad_timestamps_and_boolean(self):
        row = next(io.read_rows(self.inputs/"v2x.jsonl"))
        for kw in (dict(seen_ms=0), dict(speed_cms=True), dict(lane=-1)):
            io.write_rows(self.root/"bad", [dict(row, **kw)])
            with self.assertRaises(ValueError):
                io.read_v2x(self.root/"bad")

    def test_duplicate_keys(self):
        p = self.root/"bad"
        p.write_text('{"x":1,"x":2}\n')
        with self.assertRaises(ValueError):
            list(io.read_rows(p))


class TestDecisions(Lab):
    def test_true_warning(self):
        d = policy.decide(*self.sample())
        self.assertTrue(d.joined)
        self.assertEqual(d.action, "ALLOW")

    def test_future_information_cannot_change_a_decision(self):
        c, v = self.sample()
        contam = replace(v[-1], seen_ms=1041, accel_cmps2=-1900)
        self.assertEqual(policy.decide(c, v), policy.decide(c, v+[contam]))

    def test_time_boundary(self):
        c, v = self.sample()
        self.assertTrue(policy.decide(c, v[:-1]+[replace(v[-1], seen_ms=1040)]).joined)
        self.assertEqual(policy.decide(c, v[:-1]+[replace(v[-1], seen_ms=1041)]).action, "NO_INPUT")

    def test_order_and_duplicates(self):
        c, v = self.sample()
        self.assertEqual(policy.decide(c,v), policy.decide(c[::-1],v[::-1]))
        self.assertFalse(policy.decide(c+[c[-1]], v).joined)

    def test_equivalent_observations_preserve_unknown(self):
        a, b = self.sample("sensor"), self.sample("ambiguous")
        self.assertEqual(a, b)
        self.assertEqual(policy.decide(*a), policy.decide(*b))
        self.assertEqual(policy.decide(*a).hypothesis, "unknown")

    def test_shared_error_is_a_known_miss(self):
        self.assertEqual(self.sample("coordinated"), self.sample("genuine"))
        self.assertEqual(policy.decide(*self.sample("coordinated")).action, "ALLOW")

    def test_unrelated_track_never_correlates(self):
        c, v = self.sample("unrelated")
        self.assertFalse(policy.decide(c, v).joined)
        self.assertEqual(policy.decide(c, v).action, "ALLOW")
        self.assertEqual(policy.decide(c, v, "time_only").action, "QUARANTINE")

    def test_changing_only_actor_changes_join(self):
        c, v = self.sample()
        for changes in ({"actor": "elsewhere"}, {"lane": 10}, {"x_cm": 777777}):
            altered = [replace(x, **changes) for x in c]
            self.assertFalse(policy.decide(altered, v).joined)
            self.assertTrue(policy.decide(altered, v, "time_only").joined)

    def test_missing_streams(self):
        c, v = self.sample()
        self.assertEqual(policy.decide([], v).action, "ALLOW")
        self.assertEqual(policy.decide(c, []).action, "NO_INPUT")
        self.assertEqual(policy.decide(c, v[-1:]).hypothesis, "unknown")

    def test_rate_change_and_local_conflict(self):
        self.assertEqual(policy.decide(*self.sample("rate_change")).pattern, "cadence_change")
        d = policy.decide(*self.sample("local"))
        self.assertEqual((d.pattern, d.action), ("local_conflict","ALLOW"))

    def test_isolated_comparator(self):
        for name in self.ids:
            c, v = self.sample(name)
            d1 = policy.decide(c, v)
            d2 = policy.decide(c, v, "time_only")
            if name != "unrelated":
                self.assertEqual(d1, replace(d2, method="event_match"))


class TestDelivery(Lab):
    def result(self, family, mode):
        d = policy.decide(*self.sample(family))
        return endpoint.reconcile(endpoint.transport(d, {"mode": mode, "delay_ms": 19}))

    def test_rejected_message_actually_arrives(self):
        self.assertEqual(self.result("external", "bypass"), "received")

    def test_missing_logs_are_not_blocks(self):
        self.assertEqual(self.result("external", "unobserved"), "unknown")
        self.assertEqual(self.result("genuine", "unobserved"), "unknown")

    def test_reordered_or_contradictory_capture(self):
        for e in ([["forward",1050],["receive",1049]], [["gate_stop",1041],["receive",1060]],
                  [["forward",1041]], [], [["gate_stop",1000]]):
            self.assertEqual(endpoint.reconcile({"observer":"complete", "events":e}),"unknown")

    def test_block_loss_and_late_are_distinct(self):
        self.assertEqual(self.result("external", "normal"), "blocked")
        self.assertEqual(self.result("genuine", "loss"), "lost")
        self.assertEqual(self.result("genuine", "late"), "late")

    def test_deadline_is_inclusive(self):
        self.assertEqual(endpoint.reconcile({"observer":"complete",
                          "events":[["forward",1045], ["receive",1100]]}),"received")


class TestPipeline(Lab):
    def test_truth_has_no_effect(self):
        a, b = self.root/"a", self.root/"b"
        a.mkdir()
        b.mkdir()
        ref = pipeline.replay(self.inputs,a)
        # Prove predictions still work even with no answer key present.
        (self.inputs/"truth.jsonl").unlink()
        self.assertEqual(ref, pipeline.replay(self.inputs,b))

    def test_reference_expected_results(self):
        records, stats, _ = pipeline.run(self.root/"demo")
        self.assertEqual(len(records),96)
        m = stats["event_match"]
        self.assertEqual(m["valid"]["blocked"],0)
        self.assertEqual(m["valid"]["unresolved"],4)
        self.assertEqual(m["malicious"]["blocked"],20)
        self.assertEqual(m["answers"],60)
        self.assertEqual(m["outcomes"],dict(received=48,late=5,lost=5,blocked=30,unknown=8))
        self.assertEqual(stats["time_only"]["valid"]["blocked"],10)
        self.assertEqual(stats["time_only"]["coverage"],m["coverage"])
        self.assertEqual(stats["v2x_only"]["valid"]["blocked"],0)
        self.assertEqual(m["unintended_receipts"],3)

    def test_reproducible_with_different_seeds(self):
        a, b, c = [pipeline.run(self.root/k, groups=2, seed=s)[2]["pin"]
                   for k,s in (("a",51),("b",51),("c",52))]
        self.assertEqual(a,b)
        self.assertNotEqual(a,c)

    def test_denominator_and_duplicate_ground_truth(self):
        self.assertIsNone(metrics.ratio(0,0))
        with self.assertRaises(ValueError):
            metrics.grade([], self.inputs/"truth.jsonl")

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            pipeline.run(self.inputs)

    def test_mismatched_channel(self):
        io.write_rows(self.inputs/"channel.jsonl", [])
        with self.assertRaises(ValueError):
            pipeline.replay(self.inputs, self.root)


if __name__ == "__main__":
    unittest.main()
