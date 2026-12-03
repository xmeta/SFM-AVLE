import os
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from research.lojban_tavi import local_short_answer_pilot as p


class LocalShortAnswerPilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = p.build()
        cls.raw = p.old.encoded(cls.plan)
        cls.pin = p.old.digest(cls.raw)
        cls.manifest = p.old.encoded(p.build_manifest(cls.pin))
        cls.manifest_pin = p.old.digest(cls.manifest)

    def answer(self, req, content=None, finish="stop"):
        return p.old.encoded({"model": req["wire"]["model"], "choices": [
            {"message": {"role": "assistant", "content": req["gold"] if content is None else content},
             "finish_reason": finish}], "usage": {"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18}})

    def test_design_and_gold(self):
        d = self.plan
        self.assertEqual(len(d["requests"]),75)
        self.assertEqual([x["item_id"] for x in d["items"]],["scope-00","scope-15"])
        self.assertTrue(all(a!=b for a,b in zip(d["items"][0]["meaning"],d["items"][1]["meaning"])))
        self.assertEqual(Counter(x["gold"] for x in d["world_cells"]),{"T":2,"F":2})
        gold = "".join(c["gold"] for c in d["world_cells"])
        permuted = "".join(d["world_cells"][i]["gold"] for i in d["world_permutation"])
        self.assertNotIn(gold,("TFTF","FTFT"))
        self.assertNotIn(permuted,(gold,"TFTF","FTFT"))
        for c in d["decode_cells"]:
            self.assertNotIn(c["gold"],("ABAB","BABA"))
            self.assertEqual(Counter(c["gold"]),{"A":2,"B":2})
        for a,b in zip(*(c["gold"] for c in d["decode_cells"])):
            self.assertEqual({a,b},{"A","B"})
        previous,_=p.parents()
        self.assertNotIn("scope-15",{c["item_id"] for c in previous["items"]})
        prior=p.parent.runtime.load_plan((p.HERE/"local_world_pilot_plan.json").read_bytes())
        self.assertNotIn("scope-15",{c["item_id"] for c in prior["cells"]})
        self.assertEqual(Counter(x["pattern"] for x in d["directed_world_pairs"]),{"TT":2,"FF":2,"TF":4,"FT":4})
        self.assertEqual(len(d["world_pairs"]),6)
        self.assertEqual(sum(x["pattern"][0]!=x["pattern"][1] for x in d["world_pairs"]),4)
        self.assertEqual(sorted(d["world_permutation"]),list(range(4)))
        self.assertNotEqual(d["world_permutation"],list(range(4)))
        self.assertEqual(len({(x["arm"],x["task"],x["mode"],x["constraint"],tuple(x["cell_indices"])) for x in d["requests"]}),75)
        self.assertEqual(Counter(x["arm"] for x in d["requests"][:54]),{x["arm"]:6 for x in d["requests"][:54]})
        for i,r in enumerate(d["requests"]):
            self.assertEqual(r["sequence"],i)
            self.assertEqual(p.old.digest(p.old.encoded(r["wire"])),r["wire_sha256"])
            cells=d["decode_cells" if r["task"]=="decode" else "world_cells"]
            self.assertEqual(r["gold"],"".join(cells[j]["gold"] for j in r["cell_indices"]))
            if r["constraint"]=="grammar":
                free=next(x for x in d["requests"] if all(x[k]==r[k] for k in ("arm","task","mode","cell_indices")) and x["constraint"]=="free")
                self.assertEqual({k:v for k,v in r["wire"].items() if k!="grammar"},free["wire"])
                self.assertEqual(r["wire"]["grammar"],"root ::= "+" ".join(["[AB]" if r["task"]=="decode" else "[TF]"]*len(r["gold"])))
            if r["task"]=="decode":
                self.assertNotIn("World tables:",r["wire"]["messages"][0]["content"])
            else:
                prompt=r["wire"]["messages"][0]["content"]
                worlds=[d["world_cells"][j]["world"] for j in r["cell_indices"]]
                question=prompt.split("no spaces or explanation.\n",1)[1]
                self.assertEqual(question.splitlines(),[f"{j+1}. world {w}" for j,w in enumerate(worlds)])
                self.assertEqual([line for line in prompt.splitlines() if line in {c["world"] for c in d["world_cells"]}],worlds)
        self.assertEqual(p.load_plan(self.raw,self.pin),d)
        self.assertEqual(p.load_manifest(self.manifest,self.manifest_pin,self.pin)["total_execution_seconds"],2400)

    def test_strict_format(self):
        for r in self.plan["requests"]:
            score=p.score_response(self.answer(r),r)
            self.assertEqual(sum(score["correct"]),len(r["gold"]))
            for bad in (" "+r["gold"],r["gold"].lower(),r["gold"]+"A"):
                score=p.score_response(self.answer(r,bad),r)
                self.assertFalse(score["format_valid"])
                self.assertEqual(sum(score["correct"]),0)
            self.assertFalse(p.score_response(self.answer(r,finish="length"),r)["format_valid"])

    def test_pin_reject(self):
        for field in ("gold","wire"):
            d=p.old.strict_json(self.raw)
            if field=="gold":
                d["requests"][0]["gold"]="XXXX"
            else:
                d["requests"][0]["wire"]["temperature"]=1
            raw=p.old.encoded(d)
            with self.assertRaises(ValueError):
                p.load_plan(raw,p.old.digest(raw))
        m=p.old.strict_json(self.manifest)
        m["total_execution_seconds"]=1
        raw=p.old.encoded(m)
        with self.assertRaises(ValueError):
            p.load_manifest(raw,p.old.digest(raw),self.pin)

    def exercise(self, fail_at=None):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plan, manifest, output = root/"plan", root/"manifest", root/"out"
            plan.write_bytes(self.raw)
            manifest.write_bytes(self.manifest)
            args = SimpleNamespace(plan=plan, plan_pin=self.pin, manifest=manifest, manifest_pin=self.manifest_pin,
                                   model=root/"model", server=root/"server", output=output)
            model = self.plan["requests"][0]["wire"]["model"]
            posted = []
            def fake_http(method, path, body, deadline, raw_path):
                if method == "POST":
                    req = self.plan["requests"][len(posted)]
                    posted.append(body)
                    raw = b"bad" if len(posted)-1 == fail_at else self.answer(req)
                else:
                    raw = p.old.encoded({"status":"ok"} if path=="/health" else {"data":[{"id":model}]})
                raw_path.write_bytes(raw)
                return 200, raw
            proc = Mock()
            proc.poll.return_value = None
            with patch.object(p,"verify_runtime"), patch.object(p.socket,"socket"), \
                    patch.object(p.subprocess,"Popen",return_value=proc), patch.object(p,"stop") as stop, \
                    patch.object(p,"http",side_effect=fake_http):
                self.assertEqual(p.run(args),0 if fail_at is None else 2)
                stop.assert_called_once_with(proc)
            report = p.replay(output,self.pin,self.manifest_pin)
            n = 75 if fail_at is None else fail_at
            self.assertEqual(report["observed_batches"],n)
            self.assertEqual(report["comparison"]["frontier_status"],"COMPUTED")
            self.assertEqual(len(report["comparison"]["controls"]),21)
            for primary in report["comparison"]["primary"]:
                self.assertTrue(primary["fidelity_qualified"])
                self.assertEqual(primary["decode_correct"],8)
                self.assertEqual(primary["world_correct"],4)
                self.assertEqual(primary["world_flip_both_correct"],4)
                self.assertEqual(primary["world_nonflip_both_correct"],2)
                self.assertEqual([x["episodes"] for x in primary["planned_reuse"]],[1,10,100])
            self.assertEqual(posted,[p.old.encoded(r["wire"]) for r in self.plan["requests"][:75 if fail_at is None else n+1]])
            for row in report["rows"][:n]:
                self.assertTrue(row["format_valid"])
                self.assertEqual(row["correct"],row["decision_denominator"])
                if row["task"]=="decode":
                    self.assertEqual(row["structure_correct"],len(row["cell_indices"]))
                    self.assertEqual(row["decoded_meanings"],[self.plan["decode_cells"][i]["meaning"] for i in row["cell_indices"]])

            if fail_at is not None:
                self.assertEqual(report["failure_message"],"ENVELOPE")
                self.assertEqual((output/f"{fail_at:02d}-response.json").read_bytes(),b"bad")
                self.assertTrue(all(r["status"]=="MISSING" and r["correct"] is None for r in report["rows"][n:]))
            (output/"models.json").unlink()
            with self.assertRaises(ValueError):
                p.replay(output,self.pin,self.manifest_pin)
            public = p.replay(output,self.pin,self.manifest_pin,["models.json"])
            self.assertEqual(public["rows"],report["rows"])
            self.assertEqual(public["comparison"],report["comparison"])
            self.assertEqual(public["artifact_verification"],"PARTIAL-ORIGINALS-NOT-VERIFIED")
            with self.assertRaises(ValueError):
                p.replay(output,self.pin,self.manifest_pin,["models.json","00-wire.json"])
            (output/"00-wire.json").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                p.replay(output,self.pin,self.manifest_pin,["models.json"])

    def test_complete(self):
        self.exercise()

    def test_missing_no_retry(self):
        self.exercise(55)

    @unittest.skipUnless(os.name=="posix","POSIX signal deadline")
    def test_real_loopback_transport(self):
        req = self.plan["requests"][0]
        response = self.answer(req)
        posts = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                posts.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.send_header("Content-Length",str(len(response)))
                self.end_headers()
                self.wfile.write(response)
        server = HTTPServer(("127.0.0.1",0),Handler)
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as td, patch.object(p.parent.runtime,"PORT",server.server_port):
                self.assertIs(p.http,p.parent.http)
                path = Path(td)/"response.json"
                body = p.old.encoded(req["wire"])
                code, raw = p.http("POST","/v1/chat/completions",body,time.monotonic()+5,path)
                self.assertEqual((code,raw,path.read_bytes()),(200,response,response))
                self.assertEqual(posts,[body])
                self.assertEqual(sum(p.score_response(raw,req)["correct"]),4)
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()


if __name__=="__main__":
    unittest.main()
