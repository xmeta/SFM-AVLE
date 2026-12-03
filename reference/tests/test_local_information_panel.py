"""Offline fixed-result-independent tests for the information panel."""
import unittest
from collections import Counter
from copy import deepcopy
from research.lojban_tavi import local_information_panel as p


class InformationPanelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent = p.prior.build()
        cls.panel = p.build_panel()

    def test_preservation_and_determinism(self):
        old = self.parent["requests"]
        new = self.panel["requests"]
        self.assertEqual(len(new),180)
        self.assertEqual(new[:144],old)
        self.assertEqual(p.prior.old.encoded(new[:144]),p.prior.old.encoded(old))
        self.assertEqual(new,p.build_requests(self.parent))
        self.assertEqual(self.panel,p.build_panel())
        self.assertEqual([r["sequence"] for r in new],list(range(180)))
        self.assertEqual(sum(r["wire"]["max_tokens"] for r in new),5760)
        self.assertEqual(self.panel["completion_token_ceiling"],5760)
        self.assertEqual(Counter(r["arm"] for r in new[144:]),{a:4 for a in p.ARMS})
        self.assertEqual(len({r["matched_sequence"] for r in new[144:]}),36)
        for r in old:
            self.assertNotIn("information",r)

    def test_fixed_parent_file(self):
        path = p.prior.HERE / "local_axis_plan.json"
        self.assertTrue(path.is_file(), "fixed v040 plan required")
        raw = path.read_bytes()
        self.assertEqual(raw,p.prior.old.encoded(self.parent))
        fixed = p.prior.old.strict_json(raw)
        self.assertEqual(p.prior.old.encoded(self.panel["requests"][:144]),
                         p.prior.old.encoded(fixed["requests"]))

    def test_mask_and_matched_wire(self):
        old=self.parent["requests"]
        tail=self.panel["requests"][144:]
        groups={}
        for r in tail:
            q=old[r["matched_sequence"]]
            self.assertEqual(r["information"],"withheld")
            self.assertEqual(r["scoring_role"],"latent-label-agreement")
            self.assertEqual(r["surface_utf8_bytes"],0)
            self.assertEqual(r["gold"],q["gold"])
            for k in ("arm","task","mode","constraint","axis_indices","cell_indices","rule_utf8_bytes"):
                self.assertEqual(r[k],q[k])
            w,v=r["wire"],q["wire"]
            self.assertEqual({k:x for k,x in w.items() if k!="messages"},{k:x for k,x in v.items() if k!="messages"})
            raw=p.prior.old.encoded(w)
            self.assertEqual(r["wire_sha256"],p.prior.old.digest(raw))
            self.assertEqual(r["wire_utf8_bytes"],len(raw))
            prompt=w["messages"][0]["content"]
            source=v["messages"][0]["content"]
            ctx,target=prompt.split(p.TARGET)
            orig,original_target=source.split(p.TARGET)
            self.assertEqual(target,original_target)
            self.assertNotIn(r["gold"],prompt)
            if r["task"]=="decode":
                prefix,body=ctx.split(p.DECODE)
                before,original_body=orig.split(p.DECODE)
                self.assertEqual(prefix,before)
                self.assertEqual(body.splitlines(),["D1. [WITHHELD]",original_body.splitlines()[1],"D2. [WITHHELD]",original_body.splitlines()[3]])
                self.assertNotIn(p.TABLES,ctx)
            else:
                prefix,body=ctx.split(p.TABLES)
                before,_=orig.split(p.TABLES)
                self.assertEqual(prefix,before)
                self.assertEqual(body,"[WITHHELD]"+p.ASSERTIONS+"\n".join(f"W{i}. [WITHHELD]" for i in range(1,17)))
                self.assertNotRegex(body,r"\bw0[1-8]\b|agent target|A0|B0")
            groups.setdefault((r["arm"],r["task"]),{})[r["constraint"]]=w
        self.assertEqual(len(groups),18)
        for g in groups.values():
            self.assertEqual(set(g),{"free","grammar"})
            self.assertEqual(g["free"],{k:v for k,v in g["grammar"].items() if k!="grammar"})

    def test_fail_closed(self):
        q=next(r for r in self.parent["requests"] if r["task"]=="world")
        text=q["wire"]["messages"][0]["content"]
        for broken in (text.replace(p.TABLES,"",1),text.replace("W1. ","W99. ",1),
                       "w03 "+text,"TFFTFFTTTFFTFFTT "+text):
            with self.assertRaises(ValueError):
                p.mask_prompt(broken,"world")
        d=deepcopy(self.parent)
        d["requests"][0]["gold"]="X"
        with self.assertRaises(ValueError):
            p.build_requests(d)

    def test_no_observation_dependency(self):
        d=deepcopy(self.parent)
        d["responses"]={"0":"arbitrary hypothetical observation"}
        d["summary"]={"correct":0}
        self.assertEqual(p.build_requests(d),self.panel["requests"])
        self.assertEqual(d["requests"],self.parent["requests"])


if __name__=="__main__":
    unittest.main()
