"""Regression checks for the fixed public v0.4.0 pilot; no model inference."""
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

from research.lojban_tavi import local_axis_pilot as p


class LocalAxisPilotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = p.build()
        cls.raw = p.old.encoded(cls.plan)
        cls.pin = p.old.digest(cls.raw)
        cls.manifest = p.old.encoded(p.build_manifest(cls.pin))
        cls.mpin = p.old.digest(cls.manifest)

    def answer(self, req, content=None, finish="stop"):
        return p.old.encoded({"model":req["wire"]["model"],"choices":[
            {"message":{"role":"assistant","content":req["gold"] if content is None else content},
             "finish_reason":finish}],"usage":{"prompt_tokens":10,"completion_tokens":8,"total_tokens":18}})

    def test_fixed_files(self):
        # A registered checkout must contain both exact generated files.
        plan = p.HERE/"local_axis_plan.json"
        manifest = p.HERE/"local_axis_manifest.json"
        self.assertTrue(plan.is_file() and manifest.is_file(), "fixed files missing: prime must generate both before acceptance")
        self.assertEqual(plan.read_bytes(), self.raw)
        self.assertEqual(manifest.read_bytes(), self.manifest)
        self.assertEqual(p.load_plan(plan.read_bytes(),self.pin),self.plan)
        self.assertEqual(p.load_manifest(manifest.read_bytes(),self.mpin,self.pin),p.old.strict_json(self.manifest))

    def test_design(self):
        d=self.plan
        self.assertEqual(self.raw,p.old.encoded(p.build()))
        self.assertEqual(len(d["requests"]),144)
        self.assertEqual(len(d["world_cells"]),16)
        self.assertEqual(Counter(r["arm"] for r in d["requests"]),{r["arm"]:16 for r in d["requests"]})
        self.assertEqual(Counter(r["arm"] for r in d["requests"][:18]),{r["arm"]:2 for r in d["requests"]})
        self.assertTrue(all(r["mode"]=="batch" and r["constraint"]=="free" for r in d["requests"][:18]))
        self.assertTrue(all(not (r["mode"]=="batch" and r["constraint"]=="free") for r in d["requests"][18:]))
        self.assertEqual(Counter(c["gold"] for c in d["world_cells"]),{"T":8,"F":8})
        self.assertEqual([c["gold"] for c in d["decode_cells"]],["BAAB","ABBA"])
        self.assertEqual(sorted(d["permutation"]),list(range(16)))
        self.assertTrue(all(d["world_cells"][i]["gold"]!=d["world_cells"][j]["gold"] for i,j in enumerate(d["permutation"])))
        conditions={}
        contexts={}
        for i,r in enumerate(d["requests"]):
            self.assertEqual(r["sequence"],i)
            key=(r["arm"],r["task"],r["mode"],tuple(r["cell_indices"]),tuple(r["axis_indices"]))
            self.assertNotIn((key,r["constraint"]),conditions)
            conditions[key,r["constraint"]]=r
            wire=r["wire"]
            raw=p.old.encoded(wire)
            self.assertEqual(p.old.digest(raw),r["wire_sha256"])
            self.assertEqual(len(raw),r["wire_utf8_bytes"])
            prompt=wire["messages"][0]["content"]
            context,target=prompt.split("\n\nAnswer only these targets, in this order: ",1)
            context_key=(r["arm"],r["task"])
            self.assertEqual(context,contexts.setdefault(context_key,context))
            indices=r["cell_indices"]
            axes=r["axis_indices"]
            if r["task"]=="decode":
                self.assertNotIn("World tables:",context)
                self.assertEqual(axes,[2] if r["mode"]=="single" else [0,1,2,3])
                self.assertEqual(r["gold"],"".join(d["decode_cells"][j]["gold"][a] for j in indices for a in axes))
                query=", ".join(f"D{j+1}.{p.AXES[a]}" for j in indices for a in axes)
                self.assertEqual(indices,[0,1] if r["mode"]=="batch" else [1,0] if r["mode"]=="batch-permuted" else indices)
                alpha="AB"
            else:
                self.assertIn("World tables:",context)
                self.assertEqual(axes,[])
                self.assertEqual(r["gold"],"".join(d["world_cells"][j]["gold"] for j in indices))
                query=", ".join(f"W{j+1}" for j in indices)
                self.assertEqual(indices,list(range(16)) if r["mode"]=="batch" else d["permutation"] if r["mode"]=="batch-permuted" else indices)
                alpha="TF"
            instruction=" Use T for true and F for false." if r["task"]=="world" else " Use the listed A/B options."
            self.assertEqual(target,query+"."+instruction+" Return exactly "+str(len(r["gold"]))+" consecutive uppercase "+alpha[0]+"/"+alpha[1]+" characters, no spaces or explanation.")
            self.assertEqual(wire["max_tokens"],8 if len(r["gold"])==1 else 32 if len(r["gold"])<=8 else 64)
            if r["constraint"]=="grammar":
                self.assertEqual(wire["grammar"],"root ::= "+" ".join(["["+alpha+"]"]*len(r["gold"])))
            else:
                self.assertNotIn("grammar",wire)
        for key,constraint in conditions:
            if constraint=="grammar":
                self.assertEqual({k:v for k,v in conditions[key,constraint]["wire"].items() if k!="grammar"},conditions[key,"free"]["wire"])
        self.assertEqual(len(contexts),18)
        self.assertEqual(d["completion_token_ceiling"],sum(r["wire"]["max_tokens"] for r in d["requests"]))
        m=p.old.strict_json(self.manifest)
        self.assertEqual((m["ready_seconds"],m["request_timeout_seconds"],m["total_execution_seconds"]),(120,90,3600))
        self.assertEqual(len(m["runtime_dependencies"]),39)

    def test_strict_format_and_envelope(self):
        for r in self.plan["requests"]:
            self.assertEqual(sum(p.score_response(self.answer(r),r)["correct"]),len(r["gold"]))
            for bad in (" "+r["gold"],r["gold"].lower(),r["gold"]+"A",""):
                s=p.score_response(self.answer(r,bad),r)
                self.assertFalse(s["format_valid"])
                self.assertEqual(sum(s["correct"]),0)
            self.assertFalse(p.score_response(self.answer(r,finish="length"),r)["format_valid"])
        r=self.plan["requests"][0]
        for raw in (b"bad",b"{}",b"[]"):
            with self.assertRaises(ValueError):
                p.score_response(raw,r)

    def test_pin_reject(self):
        for field in ("gold","wire"):
            d=p.old.strict_json(self.raw)
            if field=="gold": d["requests"][0]["gold"]="XXXX"
            else: d["requests"][0]["wire"]["temperature"]=1
            raw=p.old.encoded(d)
            with self.assertRaises(ValueError):
                p.load_plan(raw,p.old.digest(raw))
        m=p.old.strict_json(self.manifest)
        m["total_execution_seconds"]=1
        raw=p.old.encoded(m)
        with self.assertRaises(ValueError):
            p.load_manifest(raw,p.old.digest(raw),self.pin)

    def exercise(self, fail_at=None, failure="ENVELOPE", invalid_at=None):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            plan,manifest,out=root/"plan",root/"manifest",root/"out"
            plan.write_bytes(self.raw)
            manifest.write_bytes(self.manifest)
            args=SimpleNamespace(plan=plan,plan_pin=self.pin,manifest=manifest,manifest_pin=self.mpin,output=out,model=root/"model",server=root/"server")
            model=self.plan["requests"][0]["wire"]["model"]
            posted=[]
            def fake_http(method,path,body,deadline,raw_path):
                if method=="POST":
                    i=len(posted)
                    posted.append(body)
                    if i==fail_at and failure=="HTTP_STATUS":
                        raw_path.write_bytes(b"error")
                        return 503,b"error"
                    raw=b"bad" if i==fail_at else self.answer(self.plan["requests"][i],"Z" if i==invalid_at else None)
                else:
                    raw=p.old.encoded({"status":"ok"} if path=="/health" else {"data":[{"id":model}]})
                raw_path.write_bytes(raw)
                return 200,raw
            proc=Mock()
            proc.poll.return_value=None
            with patch.object(p,"verify_runtime"),patch.object(p.socket,"socket"),patch.object(p.subprocess,"Popen",return_value=proc),patch.object(p,"stop") as stop,patch.object(p,"http",side_effect=fake_http):
                self.assertEqual(p.run(args),0 if fail_at is None else 2)
                stop.assert_called_once_with(proc)
            report=p.replay(out,self.pin,self.mpin)
            n=144 if fail_at is None else fail_at
            self.assertEqual(report,p.old.strict_json((out/"summary.json").read_bytes()))
            self.assertEqual(report["observed_batches"],n)
            self.assertEqual(report["run_status"],"COMPLETE" if fail_at is None else "STOPPED")
            self.assertEqual(posted,[p.old.encoded(r["wire"]) for r in self.plan["requests"][:144 if fail_at is None else n+1]])
            self.assertEqual(len(report["comparison"]["primary"]),9)
            self.assertEqual(len(report["comparison"]["controls"]),126)
            self.assertEqual(report["comparison"]["frontier_status"],"INCOMPLETE" if n<18 else "COMPUTED")
            for row in report["rows"][:n]:
                self.assertEqual(row["format_valid"],row["sequence"]!=invalid_at)
                self.assertEqual(row["correct"],0 if row["sequence"]==invalid_at else row["decision_denominator"])
            if fail_at is not None:
                self.assertEqual(report["failure_message"],failure)
                self.assertEqual(len(report["attempts"]),n+1)
                self.assertTrue(all(r["status"]=="MISSING" and r["correct"] is None for r in report["rows"][n:]))
                self.assertFalse((out/f"{n+1:03d}-attempt.json").exists())
            omitted=["models.json","server-local.log"]
            for name in omitted:
                (out/name).unlink()
            with self.assertRaises(ValueError):
                p.replay(out,self.pin,self.mpin)
            public=p.replay(out,self.pin,self.mpin,omitted)
            expected={**report,"omitted_artifacts":sorted(omitted),"artifact_verification":"PARTIAL-ORIGINALS-NOT-VERIFIED"}
            self.assertEqual(public,expected)
            with self.assertRaises(ValueError):
                p.replay(out,self.pin,self.mpin,omitted+["000-wire.json"])
            (out/"000-wire.json").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                p.replay(out,self.pin,self.mpin,omitted)

    def test_complete_with_format_failure(self):
        self.exercise(invalid_at=30)

    def test_missing_no_retry(self):
        self.exercise(5)

    def test_http_status_stop(self):
        self.exercise(19,"HTTP_STATUS")

    @unittest.skipUnless(os.name=="posix","POSIX signal deadline")
    def test_real_loopback_transport(self):
        req=next(r for r in self.plan["requests"] if r["constraint"]=="grammar")
        response=self.answer(req)
        posts=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                posts.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.send_header("Content-Length",str(len(response)))
                self.end_headers()
                self.wfile.write(response)
        server=HTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as td,patch.object(p.prior.parent.runtime,"PORT",server.server_port):
                self.assertIs(p.http,p.prior.http)
                path=Path(td)/"response.json"
                body=p.old.encoded(req["wire"])
                status,raw=p.http("POST","/v1/chat/completions",body,time.monotonic()+5,path)
                self.assertEqual((status,raw,path.read_bytes()),(200,response,response))
                self.assertEqual(posts,[body])
                self.assertEqual(sum(p.score_response(raw,req)["correct"]),len(req["gold"]))
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()


if __name__=="__main__":
    unittest.main()
