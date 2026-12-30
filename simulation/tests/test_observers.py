"""Observer experiments. All data are local, simulated measurements."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

import observer_study as cli
from verdicttrace import ghosttrace
from verdicttrace.sim import corroboration as corr, fleet, motion, observer_cases as gen
from verdicttrace.sim import observer_study as study

SIGNED = importlib.util.find_spec("cryptography") is not None


class OriginRules(unittest.TestCase):
    def test_repeating_one_measurement_cannot_create_a_quorum(self):
        votes = dict.fromkeys(fleet.SLOTS,True)
        for mode in ("shared","three_copies"):
            result = corr.origin_verdict(votes, gen.registry(mode))
            self.assertEqual(result["status"], "insufficient")
            self.assertLess(result["yes"],3)
        self.assertEqual(corr.origin_verdict(votes,gen.registry("hidden"))["status"],"support")

    def test_source_contradiction_excludes_the_entire_source(self):
        origins = dict(A="x", B="x", C="c", D="d")
        votes = dict(A=True, B=False, C=True, D=True)
        out = corr.origin_verdict(votes, origins)
        self.assertEqual(out["conflicts"], ["x"])
        self.assertEqual(out["yes"],2)
        self.assertEqual(out["status"],"insufficient")

    def test_split_and_opposition(self):
        book = gen.registry("independent")
        self.assertEqual(corr.origin_verdict(dict(A=True,B=True,C=False,D=False),book)["status"],"split")
        self.assertEqual(corr.origin_verdict(dict(A=False,B=False,C=False),book)["status"],"oppose")

    def test_missing_registry_and_unknown_vote_are_rejected(self):
        with self.assertRaises(ValueError):
            corr.origin_verdict({}, {"A":"a"})
        for bad in ({"A":1},{"guest":True}):
            with self.assertRaises(ValueError):
                corr.origin_verdict(bad,gen.registry("independent"))

    def test_hypothesis_cannot_change_other_actions(self):
        for action, review in [("NO_INPUT",False),("QUARANTINE",False),("ALLOW",False)]:
            base = motion.Decision(action,False,"test","unknown")
            self.assertEqual(corr.alternative(base,review,"oppose"),(base,review))
        base = motion.Decision("ALLOW",False,"manual_review","unknown")
        for s in ("split","insufficient","support"):
            self.assertEqual(corr.alternative(base,True,s),(base,True))
        self.assertEqual(corr.alternative(base,True,"oppose")[0].action,"QUARANTINE")
        self.assertEqual(base.action,"ALLOW")

    def test_both_worlds_share_inputs_and_channels(self):
        for i in range(12):
            pairs = list(gen.group_pairs(91,i))
            self.assertEqual(len(pairs),2)
            self.assertEqual({p.worlds[0].gap for p in pairs},{100,200})
            for p in pairs:
                a,b=p.worlds
                self.assertEqual((a.local,a.radio,a.channel),(b.local,b.radio,b.channel))
                self.assertNotEqual(a.event,b.event)

    def test_different_measurements_vs_shared_and_hidden(self):
        d = next(gen.group_pairs(91,0)).drive
        self.assertNotEqual(gen.sensors(d,"active","independent"),gen.sensors(d,"calm","independent"))
        self.assertEqual(gen.sensors(d,"active","shared"),gen.sensors(d,"calm","hidden"))
        reads = gen.sensors(d,"calm","three_copies")
        self.assertEqual(len({reads[k]["rate"] for k in "ABC"}),1)
        self.assertNotEqual(reads["D"]["rate"],reads["A"]["rate"])

    def test_agreement_measures_both_worlds(self):
        rows = [dict(label=l,group=0,pair="p",sources_status="support") for l in study.LABELS]
        out = study.rates(rows,"sources")
        self.assertEqual((out["resolved"],out["wrong"]),(0,1))
        with self.assertRaises(ValueError):
            study.rates(rows[:1],"sources")
        with self.assertRaises(ValueError):
            study.rates(rows+rows,"sources")

    def test_interval_uses_whole_groups(self):
        self.assertIsNone(study.paired_interval({0:[0,1]}))
        self.assertEqual(study.paired_interval({k:[1,0] for k in range(12)}),[.5,.5])

    def test_saved_study_denominators(self):
        d = json.loads((cli.REFERENCE/"summary.json").read_bytes())
        self.assertEqual([d[k] for k in ("scenarios","comparisons","envelopes")],[1146,9168,33234])
        self.assertFalse(d["eligible_for_gate"])
        for key,g in d["results"].items():
            for k in study.RULES:
                for m, cond in g.items():
                    r = cond[k]
                    self.assertEqual(r["n"],2*r["pairs"])
                    self.assertEqual(r["answered"],r["correct"]+r["wrong"])
                    self.assertEqual(r["n"],r["answered"]+r["insufficient"]+r["split"])
                    for l, z in cond["outcomes"][k].items():
                        self.assertEqual(z["n"],sum(z[v] for v in ("lost","late","received","unknown","blocked")))
                self.assertEqual(g["two_late"][k]["answered"],0)
                self.assertEqual(g["two_missing"][k]["answered"],0)
                self.assertIsNone(g["two_missing"][k]["error"])
            self.assertEqual(g["shared"]["sources"]["answered"],0)
            self.assertEqual(g["hidden"]["sources"]["wrong"],g["hidden"]["sources"]["pairs"])
        self.assertEqual([d["results"][str(s)]["independent"]["sources"]["resolved"]
                          for s in gen.SEEDS],[113,113,112])


@unittest.skipUnless(SIGNED,"requires optional signing dependency")
class SignedPairs(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)/"study"

    def test_run_recompute_and_derived_changes(self):
        s, anchor=study.run(self.folder,[104],2,False)
        self.assertEqual(study.verify(self.folder,**anchor),s)
        with self.assertRaises(FileExistsError):
            study.run(self.folder,[104],2,False)
        for name in ("records/0002.json","observations.csv","summary.json","anchor.json","witness/receipt.sig"):
            p=self.folder/name
            data=p.read_bytes()
            p.write_bytes(data+b"x")
            with self.assertRaises(ValueError):
                study.verify(self.folder,**anchor)
            p.write_bytes(data)

    def test_replay_checks_actor_signature_independently(self):
        _, anchor=study.run(self.folder,[104],1,False)
        rows=ghosttrace.read_verified(self.folder,**anchor)
        v=rows[1]["cases"][0]["conditions"][0]["votes"][0]
        v["signature"]="00"*64
        with self.assertRaises(ValueError):
            study.assemble(rows[0],stored=rows)

    def test_vote_arrival_cannot_be_rewritten(self):
        _,anchor=study.run(self.folder,[104],1,False)
        rows=ghosttrace.read_verified(self.folder,**anchor)
        rows[1]["cases"][0]["conditions"][0]["votes"][0]["arrival"]=1004
        with self.assertRaises(ValueError):
            study.assemble(rows[0],stored=rows)

    def test_late_members_filtered_before_sources(self):
        sign=fleet.Observers()
        votes=[sign.issue(k,"e","brake",True,arrival=1040 if k in "AB" else 1041) for k in fleet.SLOTS]
        result=corr.assess(sign.book,sign.epoch,"e","brake",votes,gen.registry("independent"))
        self.assertEqual(result["members"]["excluded"],{"late":2})
        self.assertEqual(result["sources"]["yes"],2)

    def test_duplicates_do_not_count_as_extra_members(self):
        sign=fleet.Observers()
        v=sign.issue("A","e","turn",False)
        result=corr.assess(sign.book,sign.epoch,"e","turn",[v]*4,gen.registry("independent"))
        self.assertEqual(result["sources"]["no"],1)
        self.assertEqual(result["members"]["excluded"],{"duplicate":3})

    def test_original_pair_still_reports_opposite_worlds(self):
        event="35844639068594f4889aa606"
        a,b=cli.example_pair("independent",event)["pair"]
        self.assertEqual(a["input_digest"],b["input_digest"])
        self.assertEqual((a["by_source"],b["by_source"]),("support","oppose"))
        self.assertEqual(a["original"],b["original"])
        self.assertNotEqual(a["hypothetical"],b["hypothetical"])

    def test_run_bounds(self):
        sign=fleet.Observers()
        for seeds,k in ([],1),([1,1],1),([1],0),([gen.gen.SEEDS[0]],1):
            with self.assertRaises(ValueError):
                study.config(sign.book,sign.epoch,seeds,k,False)
