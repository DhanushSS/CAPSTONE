"""Regression tests for the local-only history experiment and offline inspector."""
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verdicttrace.sim import followup, history, history_cases as gen, study as core
from verdicttrace.sim import history_study as study, history_view as view
from gap_study import REFERENCE, PIN, KEY
from verdicttrace import ghosttrace

SIGNED = importlib.util.find_spec("cryptography") is not None


class PriorEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = study.design([gen.SEEDS[0]], 1)
        cls.cuts = cls.cfg["cuts"]
        cls.cases = {(c.axis,c.gap,c.offset,c.family): c for c in gen.cases(gen.SEEDS[0], 0)}
        cls.blind = cls.cases["brake",100,0,"blind_lag"]

    def run_case(self, c):
        return study.trial(c, self.cuts)[0]

    def test_frozen_baseline(self):
        self.assertEqual(len(self.cases), 390)
        for c in self.cases.values():
            cuts = self.cuts[c.axis]
            expected = followup.attempt(c, cuts, cuts)["methods"]["cautious"]
            actual = self.run_case(c).methods["current"]
            self.assertEqual((expected["decision"]["action"], expected["review"], expected["delivery"]),
                             (actual.action, actual.review, actual.delivery))

    def test_opposite_answers_have_the_same_observations(self):
        other = self.cases["brake",100,0,"blind_twin"]
        self.assertEqual((self.blind.local,self.blind.radio), (other.local,other.radio))
        a, b = self.run_case(self.blind), self.run_case(other)
        self.assertNotEqual(a.label,b.label)
        self.assertEqual(a.methods,b.methods)
        self.assertEqual(a.methods["current"].delivery, "received")
        self.assertEqual(a.methods["200"].delivery, "blocked")

    def test_complete_track_no_fallback(self):
        for c in self.cases.values():
            if not c.gap:
                self.assertEqual(len(set(self.run_case(c).methods.values())), 1)

    def test_filters_shifted_stamps(self):
        for c in self.cases.values():
            if c.offset:
                methods = self.run_case(c).methods
                self.assertTrue(all(methods[str(n)] == methods["current"] for n in history.LIMITS))

    def test_age_limits_inclusive(self):
        for gap in gen.GAPS:
            r = self.run_case(self.cases["brake",gap,0,"sustained"])
            self.assertEqual(r.age,gap)
            for n in history.LIMITS:
                self.assertEqual(r.methods[str(n)].action=="QUARANTINE", gap<=n)

    def test_conflicting_duplicates_disable_history(self):
        tail = self.blind.local
        self.assertEqual(history.past_tail(tail+(tail[-1],)), tail)
        self.assertFalse(history.past_tail(tail+(replace(tail[-1],rate=777),)))
        self.assertEqual(history.past_tail(reversed(tail)),tail)

    def test_future_or_late_does_not_affect_output(self):
        c = self.blind
        for t, seen in ((1000,1041),(1001,1021),(900,1041)):
            extra = replace(c.local[-1],t=t,seen=seen,rate=111)
            self.assertEqual(self.run_case(c).methods, self.run_case(replace(c,local=c.local+(extra,))).methods)

    def test_two_timestamps_are_required(self):
        c = self.blind
        left = list(c.local)
        left[-2] = replace(left[-2],t=801)
        self.assertEqual(self.run_case(replace(c,local=tuple(left))).context, "unaligned")

    def test_historical_position_check(self):
        c = self.blind
        for k in (-2,-1):
            left = list(c.local)
            left[k] = replace(left[k],position=left[k].position+5)
            row = self.run_case(replace(c,local=tuple(left)))
            self.assertEqual(row.context, "position")
            self.assertEqual(row.methods["200"],row.methods["current"])

    def test_different_actor_and_lane_rejected(self):
        for family in ("lane_change","other_actor"):
            row = self.run_case(self.cases["brake",100,0,family])
            self.assertEqual(row.context,"identity")
            self.assertEqual(len(set(row.methods.values())),1)

    def test_cutoff_and_missing_local(self):
        c = self.cases["brake",100,0,"radio_late"]
        self.assertTrue(all(r.action=="NO_INPUT" for r in self.run_case(c).methods.values()))
        self.assertEqual(self.run_case(replace(self.blind,local=())).context,"absent")

    def test_never_count_an_ignored_hold(self):
        r = self.run_case(replace(self.blind,channel={"mode":"bypass","delay_ms":6}))
        self.assertEqual(r.methods["200"].action,"QUARANTINE")
        self.assertEqual(r.methods["200"].delivery,"received")
        self.assertEqual(study.tally([r])["200"]["valid"]["hold_but_arrived"],1)

    def test_current_join_never_fabricated(self):
        for c in self.cases.values():
            if c.gap:
                self.assertFalse(any(x.joined for x in self.run_case(c).methods.values()))

    def test_selector_never_fills_a_gap(self):
        rows = self.blind.local
        prior = history.past_tail(rows[:-2]+rows[-1:])
        self.assertEqual(prior, rows[-1:])
        self.assertEqual(history.past_tail(self.cases["brake",0,0,"genuine"].local), ())

    def test_decisions_ignore_truth_and_delivery(self):
        c = self.blind
        r = self.run_case(replace(c, family="bias", gap=500, offset=40,
                                  channel={"mode":"unobserved","delay_ms":6}))
        for k, result in self.run_case(c).methods.items():
            self.assertEqual(result[:-1],r.methods[k][:-1])
            self.assertEqual(r.methods[k].delivery,"unknown")


class HistoryOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = study.design([91562],1)
        cls.records, cls.runs = study.experiment(cls.cfg)
        cls.rows = cls.runs[0]

    def test_design_rejects_bad_inputs(self):
        for seeds,k in [([],1),([1,1],1),([-1],10),([1],0),([1],121),([True],2)]:
            with self.assertRaises(ValueError):
                study.design(seeds,k)

    def test_denominators_and_paired_counts(self):
        s = study.summarize(self.rows)
        self.assertEqual(s["n"],390)
        for m in history.METHODS:
            for label,n in zip(study.LABELS,(234,130,26)):
                t = s["overall"][m][label]
                self.assertEqual(t["n"], n)
                self.assertEqual(sum(t[o] for o in core.OUTCOMES),n)
                if m!="current":
                    p=s["paired"][m][label]
                    self.assertEqual(t["blocked"]-s["overall"]["current"][label]["blocked"],
                                     p["added"]-p["removed"])
                    self.assertIsNone(p["interval_pp"])

    def test_incomplete_comparison_fails(self):
        with self.assertRaises(ValueError):
            study.comparison(self.rows+[self.rows[0]._replace(group=1)], "200", "valid")

    def test_view_is_selected_before_labels(self):
        original = view.queue(self.cfg,self.rows)
        self.assertEqual({x["id"] for x in original},{r.event for r in self.rows if view.changed(r)})
        self.assertTrue(all(r.methods["current"].review and not r.methods["200"].review
                            for r in self.rows if view.changed(r)))
        self.assertEqual(view.find(self.cfg, self.rows[0].event)["row"],self.rows[0]._asdict())
        with self.assertRaises(ValueError):
            view.find(self.cfg, "missing")

    def test_verified_run_and_mutations(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)/"fresh"
            report, rows, anchor = study.run(folder,self.cfg)
            self.assertEqual(study.verify(folder,**anchor),(report,rows))
            with self.assertRaises(FileExistsError):
                study.run(folder,self.cfg)
            for name in ("records/0002.json","summary.json","primary.csv"):
                p = folder/name
                old = p.read_bytes()
                p.write_bytes(old+b"X")
                with self.assertRaises(ValueError):
                    study.verify(folder, **anchor)
                p.write_bytes(old)

    def test_reference_anchor_and_examples(self):
        self.assertTrue(ghosttrace.verify(REFERENCE,pin=PIN)["ok"])
        data = json.loads((REFERENCE/"summary.json").read_bytes())
        self.assertEqual([s["n"] for s in data["runs"]],[23400]*3)
        self.assertFalse(data["decision"]["meets_criteria"])
        self.assertEqual([r["paired"]["200"]["valid"]["added"] for r in data["runs"]],[142,144,142])

    @unittest.skipUnless(SIGNED, "optional signature support")
    def test_signature_and_wrong_key(self):
        self.assertTrue(ghosttrace.verify(REFERENCE,pin=PIN,public_key=KEY)["ok"])
        self.assertFalse(ghosttrace.verify(REFERENCE,pin=PIN,public_key="00"*32)["ok"])
