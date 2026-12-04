import copy
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_prospective_bridge as b


class ProspectiveBridgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s,cls.o=b.public_fixture()
        cls.e=b.execution(cls.s)
        cls.ep=b.sha(cls.e)
        cls.g=b.grading(cls.s,cls.o,cls.e,cls.ep)
        cls.gp=b.sha(cls.g)
        cls.rows=b.exact_json(cls.e)["requests"]
        cls.keys=b.exact_json(cls.g)["rows"]

    def grade(self, attempts):
        t=b.seal_transcript(self.e,self.ep,attempts)
        return b.score(self.s,self.o,self.e,self.ep,self.g,self.gp,t,b.sha(t))

    def test_gold_free_all_nine_surface_wire_oracle(self):
        e=b.exact_json(self.e)
        self.assertFalse(e["authorized"])
        self.assertEqual(e["context_validation"],"PENDING")
        self.assertEqual(len(self.rows),180)
        self.assertEqual(set(r["arm"] for r in self.rows),set(b.ARMS))
        self.assertEqual(sum(r["wire"]["max_tokens"] for r in self.rows),5760)
        self.assertNotIn(b'"gold":',self.e)
        self.assertNotIn(b'"matched_sequence":',self.e)
        self.assertNotIn(b'"indices":',self.e)
        self.assertNotIn(b'"truth":',self.e)
        for arm in b.ARMS:
            rr=[(r,k) for r,k in zip(self.rows,self.keys) if r["arm"]==arm]
            self.assertEqual(len(rr),20)
            for r,k in rr:
                self.assertEqual(set(r["wire"]),{"max_tokens","messages","model","n","seed","stream","temperature"})
                self.assertEqual(b.sha(b.pub.encoded(r["wire"])),k["wire_sha256"])
                if r["role"]=="semantic-strict":
                    self.assertEqual(b.wire_oracle(r),k["gold"])
                else:
                    with self.assertRaises(ValueError): b.wire_oracle(r)
                    self.assertEqual(k["gold"],self.keys[k["matched_sequence"]]["gold"])
        # Both public synthetic packets are distinct, and no latent truth is
        # supplied to the semantic wire oracle.
        self.assertNotEqual(self.ep,self.gp)

    def test_full_vector_balance_and_science_block(self):
        with patch.object(b.runner,"run",side_effect=AssertionError("run forbidden")), \
             patch.object(b.runner,"http",side_effect=AssertionError("HTTP forbidden")), \
             patch.object(b.runner.subprocess,"Popen",side_effect=AssertionError("spawn forbidden")):
            r=b.evaluate()
        self.assertEqual(r["lookup"]["semantic"]["correct"],1152)
        self.assertEqual(r["oracle"]["semantic"]["correct"],2304)
        self.assertEqual(r["lookup"]["synthetic_fidelity_front"],[])
        for key in ("lookup","oracle"):
            x=r[key]
            self.assertEqual(x["semantic"]["planned_decisions"],2304)
            self.assertEqual(x["latent"]["correct"],288)
            self.assertEqual(x["latent"]["planned_decisions"],576)
            self.assertEqual(x["scientific_admission"],"BLOCKED")
            self.assertIsNone(x["actual_observed_cost"])
            self.assertIsNone(x["descriptive_front"])
            self.assertIsNone(x["fidelity_constrained_front"])
            for arm in b.ARMS:
                a=x["by_arm"][arm]
                self.assertEqual(a["semantic"]["correct"],128 if key=="lookup" else 256)
                self.assertEqual(a["latent"]["correct"],32)
                for axis in b.AXES:
                    v=a["axes"][axis]
                    self.assertEqual(v["decode_correct"],16 if key=="lookup" else 32)
                    self.assertEqual(v["world_pair_planned"],64)
                    self.assertGreater(v["world_flip"]["planned"],0)
                    if key=="oracle":
                        self.assertEqual(v["world_both_correct"],64)
        self.assertEqual(r["offline_blockers"],list(b.gate.BLOCKERS))
        self.assertEqual(r["blockers_removed"],0)

    def test_external_input_not_hardcoded(self):
        s=b.exact_json(self.s); o=b.exact_json(self.o)
        s["worlds"].reverse();s["world_orders"].reverse();s["decode_groups"].reverse()
        o["truth"].reverse()
        sr=b.pub.encoded(s);orr=b.pub.encoded(o)
        er=b.execution(sr)
        self.assertNotEqual(er,self.e)
        with self.assertRaises(ValueError):b.grading(sr,self.o,er,b.sha(er))
        gr=b.grading(sr,orr,er,b.sha(er))
        self.assertNotEqual(gr,self.g)
        for r,k in zip(b.exact_json(er)["requests"],b.exact_json(gr)["rows"]):
            if r["role"]=="semantic-strict":
                self.assertEqual(b.wire_oracle(r),k["gold"])

    def test_invalid_sample_or_oracle_or_packet(self):
        s=b.exact_json(self.s)
        for key,mutate in (
            ("worlds",lambda x:x.__setitem__(0,[3,3,3,3])),
            ("worlds",lambda x:x.__setitem__(0,[True,0,0,15])),
            ("world_orders",lambda x:x[0].__setitem__(0,x[0][1])),
            ("decode_groups",lambda x:x[1].__setitem__(0,0))):
            bad=copy.deepcopy(s);mutate(bad[key])
            with self.subTest(key=key), self.assertRaises(ValueError):b.execution(b.pub.encoded(bad))
        o=b.exact_json(self.o);o["truth"][0][0]=not o["truth"][0][0]
        with self.assertRaises(ValueError):b.grading(self.s,b.pub.encoded(o),self.e,self.ep)
        bad=b.exact_json(self.e);bad["requests"][0]["wire"]["messages"][0]["content"]+=" "
        raw=b.pub.encoded(bad)
        with self.assertRaises(ValueError):b.grading(self.s,self.o,raw,b.sha(raw))
        with self.assertRaises(ValueError):b.grading(self.s,self.o,self.e,"0"*64)

    def test_failures_missing_and_transcript_pin(self):
        for reason,status,raw in (("TRANSPORT",None,None),("HTTP_STATUS",503,b"synthetic error"),
                                  ("ENVELOPE",200,b"{}"),("DEADLINE",None,None),
                                  ("INTERRUPTED",None,None)):
            aa=b.synthetic_attempts(self.e,self.g,True)[:2]
            aa[0]["response"]=b.gate.envelope(self.rows[0]," "+self.keys[0]["gold"])
            aa[1].update(state="FAILED",http_status=status,failure=reason,response=raw)
            r=self.grade(aa)
            self.assertEqual(r["outcomes"],{"OBSERVED-FORMAT-INVALID":1,"FAILED-"+reason:1,"NOT-ATTEMPTED":178})
            self.assertIsNone(r["synthetic_fidelity_front"])
            self.assertIsNone(r["actual_observed_cost"])
            self.assertEqual(r["semantic"]["observed_decisions"]+r["latent"]["observed_decisions"],16)
        r=self.grade([])
        self.assertIsNone(r["semantic"]["correct"])
        self.assertIsNone(r["latent"]["correct"])
        aa=b.synthetic_attempts(self.e,self.g,True)[:2]
        t=b.seal_transcript(self.e,self.ep,aa)
        with self.assertRaises(ValueError):b.score(self.s,self.o,self.e,self.ep,self.g,self.gp,t+b" ",b.sha(t))
        forged=b.exact_json(self.g);forged["rows"][0]["gold"]="T"*16
        raw=b.pub.encoded(forged)
        with self.assertRaises(ValueError):b.score(self.s,self.o,self.e,self.ep,raw,b.sha(raw),t,b.sha(t))
        aa[0].update(state="FAILED",http_status=None,failure="TRANSPORT",response=None)
        with self.assertRaises(ValueError):b.seal_transcript(self.e,self.ep,aa)
        aa=b.synthetic_attempts(self.e,self.g,True)[:1]
        aa[0].update(state="FAILED",failure="ENVELOPE")
        with self.assertRaises(ValueError):self.grade(aa)
        aa[0]["wire_sha256"]="0"*64
        with self.assertRaises(ValueError):b.seal_transcript(self.e,self.ep,aa)

    def test_registered_fragment_and_world_parser(self):
        good="ro da poi ke'a cmima ko'a ku'o su'o de poi ke'a cmima ko'e ku'o zo'u de viska da"
        self.assertEqual(b.surface_axes("lojban",good),("see","yx","xy",False))
        for bad in (good+" da",good.replace("su'o de","su'o da"),good.replace("ko'e","ko'a"),
                    good.replace("ro da","ro  da"),good.replace("viska","prami")):
            with self.assertRaises(ValueError):b.surface_axes("lojban",bad)
        table=b.world_text([15,0,0,15])
        r=b._visible_world(table)
        self.assertTrue(b._visible_truth(("see","xy","xy",False),r))
        self.assertFalse(b._visible_truth(("see","yx","xy",False),r))
        lines=table.splitlines();lines[-1]=lines[-2]
        with self.assertRaises(ValueError):b._visible_world("\n".join(lines))
