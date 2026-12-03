import tempfile
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from research.lojban_tavi import local_world_pilot_v013 as p


class LocalWorldPilotV013Test(unittest.TestCase):
    def setUp(self):
        # Local frozen plan is available in the pilot workspace; CI regenerates it
        # from the unmodified LF checkout when the private workspace is absent.
        frozen = Path(__file__).resolve().parents[2]/".local-world-pilot-20261204/plan-v011.json"
        self.raw = frozen.read_bytes() if frozen.exists() else p.old.encoded(p.old.build())
        self.plan = p.load_plan(self.raw)
        c = p.old.strict_json(p.old.CONTRACT.read_bytes())
        self.manifest = {"protocol": p.PROTOCOL, "plan_sha256": p.PLAN_PIN,
                         "model_sha256": c["model"]["model_sha256"], "server_sha256": "a"*64,
                         "server_args": c["model"]["server_args"], "ready_seconds": 45,
                         "request_timeout_seconds": 60, "total_execution_seconds": 240,
                         "runtime_dependencies": {"lib.so": "b"*64}}

    def test_pins(self):
        self.assertEqual(p.load_plan(self.raw), self.plan)
        with self.assertRaises(ValueError):
            p.load_plan(self.raw+b" ")
        raw = p.old.encoded(self.manifest)
        self.assertEqual(p.load_manifest(raw, p.old.digest(raw)), self.manifest)
        with self.assertRaises(ValueError):
            p.load_manifest(raw+b" ", p.old.digest(raw))
        for key, value in (("ready_seconds", True), ("server_args", ["--host", "0.0.0.0"]),
                           ("runtime_dependencies", {"../lib.so": "b"*64})):
            raw = p.old.encoded({**self.manifest, key: value})
            with self.assertRaises(ValueError):
                p.load_manifest(raw, p.old.digest(raw))

    def exercise(self, fail_at=None):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plan, manifest, output = root/"plan", root/"manifest", root/"out"
            plan.write_bytes(self.raw)
            manifest.write_bytes(p.old.encoded(self.manifest))
            pin = p.old.file_digest(manifest)
            args = SimpleNamespace(plan=plan, manifest=manifest, manifest_pin=pin,
                                   model=root/"model", server=root/"server", output=output)
            model = self.plan["requests"][0]["wire"]["model"]
            gold = "".join(c["gold"] for c in self.plan["cells"])
            answer = p.old.encoded({"model": model, "choices": [{"message": {"role": "assistant", "content": gold}, "finish_reason": "stop"}],
                                    "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13}})
            posted = []
            def http(method, path, body, deadline, raw_path):
                if method == "POST":
                    posted.append(body)
                    raw = b"bad" if len(posted)-1 == fail_at else answer
                else:
                    raw = p.old.encoded({"status": "ok"} if path == "/health" else {"data": [{"id": model}]})
                raw_path.write_bytes(raw)
                return 200, raw
            proc = Mock()
            proc.poll.return_value = None
            with patch.object(p, "verify_runtime"), patch.object(p.socket, "socket"), \
                    patch.object(p.subprocess, "Popen", return_value=proc), patch.object(p, "stop") as stop, \
                    patch.object(p, "http", side_effect=http):
                self.assertEqual(p.run(args), 0 if fail_at is None else 2)
                stop.assert_called_once_with(proc)
            report = p.replay(output, pin)
            n = 9 if fail_at is None else fail_at
            self.assertEqual(report["observed_batches"], n)
            self.assertEqual(posted, [p.old.encoded(r["wire"]) for r in self.plan["requests"][:9 if fail_at is None else n+1]])
            old = p.old.summarize(self.plan, {r["arm"]: answer for r in self.plan["requests"][:n]})
            for key in ("rows", "frontier_status", "fidelity_constrained_front", "descriptive_front"):
                self.assertEqual(report[key], old[key])
            if fail_at is not None:
                self.assertEqual(report["failure_message"], "ENVELOPE")
                self.assertEqual((output/f"{fail_at:02d}-response.json").read_bytes(), b"bad")
            (output/"models.json").unlink()
            with self.assertRaises(ValueError):
                p.replay(output, pin)
            public = p.replay(output, pin, ["models.json"])
            self.assertEqual(public["rows"], report["rows"])
            self.assertEqual(public["artifact_verification"], "PARTIAL-ORIGINALS-NOT-VERIFIED")
            with self.assertRaises(ValueError):
                p.replay(output, pin, ["00-wire.json", "models.json"])
            (output/"00-wire.json").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                p.replay(output, pin, ["models.json"])

    def test_complete(self):
        self.exercise()

    def test_missing_no_retry(self):
        self.exercise(2)

    @unittest.skipUnless(os.name == "posix", "POSIX signal deadline")
    def test_real_loopback_transport(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self, raw):
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                requests.append((self.command, self.path, None))
                self.respond(b'{"status":"ok"}')

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                requests.append((self.command, self.path, body))
                self.respond(b'{"reply":"test"}')

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as td, patch.object(p, "PORT", server.server_port):
                path = Path(td) / "get.json"
                self.assertEqual(p.http("GET", "/health", None, time.monotonic()+5, path), (200, b'{"status":"ok"}'))
                self.assertEqual(path.read_bytes(), b'{"status":"ok"}')
                path = Path(td) / "post.json"
                self.assertEqual(p.http("POST", "/v1/chat/completions", b'{}', time.monotonic()+5, path), (200, b'{"reply":"test"}'))
                self.assertEqual(path.read_bytes(), b'{"reply":"test"}')
                self.assertEqual(requests, [("GET", "/health", None), ("POST", "/v1/chat/completions", b'{}')])
            self.assertEqual(p.failure_code(OSError()), "TRANSPORT")
            self.assertEqual(p.failure_code(AttributeError()), "INTERNAL")
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()


if __name__ == "__main__":
    unittest.main()
