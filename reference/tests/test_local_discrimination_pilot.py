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

from research.lojban_tavi import local_discrimination_pilot as p


class LocalDiscriminationPilotTest(unittest.TestCase):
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
        self.assertEqual(len(d["requests"]), 18)
        self.assertEqual(len({(r["arm"], r["task"]) for r in d["requests"]}), 18)
        self.assertEqual([r["arm"] for r in d["requests"][:9]], [r["arm"] for r in d["requests"][9:]])
        self.assertEqual(Counter(c["gold"] for c in d["world_cells"]), {"T":8,"F":8})
        self.assertEqual(Counter(r["pattern"] for r in d["world_pairs"]), {"TT":2,"FF":2,"TF":2,"FT":2})
        self.assertEqual(d["gold_sha256"], p.old.file_digest(Path(p.independent_gold.__file__)))
        self.assertEqual(d["analysis_sha256"], p.old.file_digest(Path(p.analysis.__file__)))
        self.assertEqual(d["analysis_contract"], p.analysis.CONTRACT)
        _, _, census = p.old.matched.prepare()
        lookup = {r["id"]:r for r in census}
        for cell in d["world_cells"]:
            r = lookup[d["items"][cell["item_index"]]["item_id"]]
            self.assertEqual(cell["gold"] == "T", p.old.world.worlds.evaluate(r["ast"], cell["world"]))
            self.assertEqual(cell["gold"] == "T", p.old.matched.independent_truth(r["meaning"][1:], cell["world"]))
            self.assertEqual(cell["gold"] == "T", p.independent_gold.truth(r["id"], cell["world"]))
            self.assertEqual(tuple(r["meaning"][1:]), p.independent_gold.axes(r["id"]))
        for pair in d["world_pairs"]:
            a,b = [d["world_cells"][i] for i in pair["positions"]]
            self.assertEqual(a["item_index"], b["item_index"])
            self.assertNotEqual(a["world"], b["world"])
            self.assertEqual(a["gold"]+b["gold"], pair["pattern"])
        for axis, values in enumerate(p.VALUES):
            cells = d["decode_cells"]
            self.assertEqual(Counter(c["gold"][axis] for c in cells), {"A":4,"B":4})
            self.assertIn(sum(c["options"][axis][0]==values[0] for c in cells), (3,4,5))
            for c in cells:
                self.assertEqual(c["options"][axis]["AB".index(c["gold"][axis])], c["meaning"][axis])
        for i, req in enumerate(d["requests"]):
            self.assertEqual(req["sequence"], i)
            self.assertEqual(p.old.digest(p.old.encoded(req["wire"])), req["wire_sha256"])
            self.assertEqual(len(req["gold"]), 32 if req["task"] == "decode" else 16)
            self.assertEqual(req["wire_utf8_bytes"], len(p.old.encoded(req["wire"])))
            self.assertGreater(req["surface_utf8_bytes"], 0)
            self.assertGreater(req["rule_utf8_bytes"], 0)
            if req["task"] == "decode":
                self.assertNotIn("World tables:", req["wire"]["messages"][0]["content"])
                self.assertEqual(req["wire"]["max_tokens"], 64)
        self.assertEqual(p.load_plan(self.raw, self.pin), d)
        self.assertEqual(p.load_manifest(self.manifest, self.manifest_pin, self.pin)["total_execution_seconds"],900)

    def test_reject_changed_wire_gold_manifest(self):
        for key in ("gold", "wire"):
            d = p.old.strict_json(self.raw)
            if key == "gold":
                d["requests"][0]["gold"] = "A"*32
            else:
                d["requests"][0]["wire"]["temperature"] = 1
            raw = p.old.encoded(d)
            with self.assertRaisesRegex(ValueError, "registered plan mismatch"):
                p.load_plan(raw, p.old.digest(raw))
        m = p.old.strict_json(self.manifest)
        m["runtime_dependencies"].pop(next(iter(m["runtime_dependencies"])))
        raw = p.old.encoded(m)
        with self.assertRaises(ValueError):
            p.load_manifest(raw, p.old.digest(raw), self.pin)

    def test_format_and_attribute_scoring(self):
        req = self.plan["requests"][0]
        for content in (" "+req["gold"], req["gold"][:-1], req["gold"].lower()):
            score = p.score_response(self.answer(req,content), req)
            self.assertFalse(score["format_valid"])
            self.assertEqual(sum(score["correct"]),0)
        bad = ("B" if req["gold"][0]=="A" else "A")+req["gold"][1:]
        row = p.summarize(self.plan,{(req["arm"],req["task"]):self.answer(req,bad)})["rows"][0]
        self.assertEqual(row["correct"],31)
        self.assertEqual(row["attribute_correct"]["predicate"],7)
        self.assertEqual(row["structure_correct"],7)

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
            n = 18 if fail_at is None else fail_at
            self.assertEqual(report["observed_batches"],n)
            self.assertEqual(report["comparison"]["frontier_status"], "COMPUTED" if fail_at is None else "INCOMPLETE")
            self.assertEqual(posted,[p.old.encoded(r["wire"]) for r in self.plan["requests"][:18 if fail_at is None else n+1]])
            for row in report["rows"][:n]:
                self.assertTrue(row["format_valid"])
                self.assertEqual(row["correct"],row["decision_denominator"])
                if row["task"]=="decode":
                    self.assertEqual(row["structure_correct"],8)
                    self.assertEqual(row["decoded_meanings"],[c["meaning"] for c in self.plan["decode_cells"]])
                else:
                    self.assertEqual(row["pair_both_correct"],{"flip":4,"nonflip":4})
                    self.assertEqual(row["pair_relation_correct"],{"flip":4,"nonflip":4})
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
        self.exercise(10)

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
            with tempfile.TemporaryDirectory() as td, patch.object(p.runtime,"PORT",server.server_port):
                self.assertIs(p.http,p.runtime.http)
                path = Path(td)/"response.json"
                body = p.old.encoded(req["wire"])
                code, raw = p.http("POST","/v1/chat/completions",body,time.monotonic()+5,path)
                self.assertEqual((code,raw,path.read_bytes()),(200,response,response))
                self.assertEqual(posts,[body])
                self.assertEqual(sum(p.score_response(raw,req)["correct"]),32)
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()


if __name__=="__main__":
    unittest.main()
