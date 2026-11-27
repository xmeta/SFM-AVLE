import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from sfm_avle_ref import decoder_trial as trial
from sfm_avle_ref import local_decoder as local
from sfm_avle_ref.benchmarks import generate


class LocalDecoderTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.reply = {"model": "fixture", "choices": [{"message": {"role": "assistant", "content": "bad JSON"}}]}
        self.status = 200
        self.framing = "close"
        case = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                case.calls.append((self.path, data))
                self.send_response(case.status)
                body = json.dumps(case.reply).encode()
                if case.framing in ("length", "short"):
                    self.send_header("Content-Length", str(len(body) + (20 if case.framing == "short" else 0)))
                if case.framing in ("chunked", "bad-chunk", "missing-final", "missing-crlf"):
                    self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                if case.framing in ("chunked", "bad-chunk", "missing-final", "missing-crlf"):
                    data = f"{len(body):x}\r\n".encode() + body
                    data += b"XX" if case.framing == "bad-chunk" else b"\r\n"
                    if case.framing != "missing-final":
                        data += b"0\r\n" if case.framing == "missing-crlf" else b"0\r\n\r\n"
                    self.wfile.write(data)
                else:
                    self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join)
        self.addCleanup(self.server.shutdown)
        self.cfg = {"schema": "sfm-avle-local-chat-config/v1", "host": "127.0.0.1",
                    "port": self.server.server_port, "model_family": "synthetic", "model_id": "fixture",
                    "model_revision": "test-double", "temperature": 0, "max_tokens": 256,
                    "http_timeout_seconds": 2}
        self.req = trial.request_for("test expression", "synthetic grammar")

    def test_raw_content_and_request_boundary(self):
        self.assertEqual(b"bad JSON", local.decode(self.cfg, self.req))
        path, body = self.calls[0]
        self.assertEqual("/v1/chat/completions", path)
        self.assertFalse(body["stream"])
        self.assertEqual(1, body["n"])
        self.assertEqual(self.req, json.loads(body["messages"][1]["content"]))
        self.assertNotIn("gold", self.req)
        self.assertEqual("fixture", body["model"])
        self.assertEqual(256, body["max_tokens"])
        self.reply["choices"][0]["message"].update(content=None, refusal="refusal")
        self.assertEqual(b'{"status":"abstain"}', local.decode(self.cfg, self.req))

    def test_endpoint_and_protocol_errors(self):
        for host in ("localhost", "127.0.0.1.example.org", "192.168.0.1", "8.8.8.8"):
            with self.assertRaisesRegex(ValueError, "loopback"):
                local.config_from(local.json_bytes(dict(self.cfg, host=host)))
        with self.assertRaisesRegex(ValueError, "loopback"):
            local.decode(dict(self.cfg, host="192.168.0.1"), self.req)
        self.assertEqual([], self.calls)
        self.status = 302
        with self.assertRaisesRegex(ValueError, "302"):
            local.decode(self.cfg, self.req)
        self.assertEqual(1, len(self.calls))
        self.status = 200
        self.reply["model"] = "other"
        with self.assertRaisesRegex(ValueError, "model echo"):
            local.decode(self.cfg, self.req)
        self.reply["model"] = "fixture"
        with patch.object(local, "MAX_HTTP_BYTES", 8):
            with self.assertRaisesRegex(ValueError, "limit"):
                local.decode(self.cfg, self.req)

    def test_local_runner_with_real_loopback_transport(self):
        benchmark = generate("KNOWN", seed=7, count=1)
        b = local.json_bytes(benchmark)
        s = local.json_bytes({"schema": "sfm-avle-decoder-surfaces/v1", "leu_id": "toy/1",
                              "benchmark_sha256": trial.digest(b),
                              "items": [{"item_id": benchmark["items"][0]["id"], "surface": "fixture"}]})
        spec = b"synthetic fixture grammar"
        cfg = local.json_bytes(self.cfg)
        evidence = b"synthetic HTTP server, not a real model"
        p, m = local.make_plan(self.cfg, cfg, evidence, b, s, spec, trial_id="test/1",
                               preregistration_id="fixture/1", execution_kind="SYNTHETIC-CONFORMANCE",
                               timeout_seconds=5)
        self.reply["choices"][0]["message"]["content"] = json.dumps({"status": "ok", "cmr": benchmark["items"][0]["cmr"]})
        with tempfile.TemporaryDirectory() as d:
            config_path, evidence_path = Path(d) / "config", Path(d) / "evidence"
            config_path.write_bytes(cfg)
            evidence_path.write_bytes(evidence)
            report = local.run_local(p, b, s, spec, m, config_path, evidence_path)
            self.assertEqual(1, report["exact_recovery_rate"])
            self.assertEqual("SYNTHETIC-CONFORMANCE", report["plan"]["execution_kind"])
            self.assertEqual("LOCAL-FILE-DIGESTS-MATCHED", report["local_adapter_evidence"]["status"])
            self.assertEqual("NONE", report["certification_effect"])
            self.assertEqual(1, len(self.calls))
            self.assertEqual("CONTENT", report["rows"][0]["adapter_diagnostic"]["reason"])
            with patch("sfm_avle_ref.decoder_trial.implementation_source_sha256", return_value="a"*64):
                with self.assertRaisesRegex(ValueError, "prepared reference source digest mismatch"):
                    local.run_local(p, b, s, spec, m, config_path, evidence_path)
            self.assertEqual(1, len(self.calls))
            evidence_path.write_bytes(evidence + b"!")
            with self.assertRaisesRegex(ValueError, "evidence bytes"):
                local.run_local(p, b, s, spec, m, config_path, evidence_path)
            self.assertEqual(1, len(self.calls))
            evidence_path.write_bytes(evidence)
            config_path.write_bytes(cfg + b" ")
            with self.assertRaisesRegex(ValueError, "evidence bytes"):
                local.run_local(p, b, s, spec, m, config_path, evidence_path)
            self.assertEqual(1, len(self.calls))

    def test_publication_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "report.json"
            trial.preflight_report(out)
            self.assertFalse(out.exists())
            self.assertEqual([], list(Path(d).iterdir()))
            with patch("sfm_avle_ref.decoder_trial.os.link", side_effect=OSError("unsupported")):
                with self.assertRaises(OSError):
                    trial.preflight_report(out)
            self.assertEqual([], list(Path(d).iterdir()))
            with self.assertRaises(OSError):
                trial.preflight_report(Path(d) / "missing" / "report.json")


    def test_cli_prepare_run_and_preflight(self):
        benchmark = generate("KNOWN", seed=7, count=1)
        b = local.json_bytes(benchmark)
        s = local.json_bytes({"schema": "sfm-avle-decoder-surfaces/v1", "leu_id": "toy/1",
                              "benchmark_sha256": trial.digest(b),
                              "items": [{"item_id": benchmark["items"][0]["id"], "surface": "fixture"}]})
        self.reply["choices"][0]["message"]["content"] = json.dumps({"status": "ok", "cmr": benchmark["items"][0]["cmr"]})
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            inputs = {"benchmark": b, "surfaces": s, "specification": b"synthetic grammar",
                      "config": local.json_bytes(self.cfg), "model-evidence": b"synthetic fixture"}
            base = [sys.executable, "-m", "sfm_avle_ref.local_decoder"]
            env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
            args = base + ["prepare"]
            for key, value in inputs.items():
                path = root / key
                path.write_bytes(value)
                args.extend(["--" + key, str(path)])
            bundle = root / "bundle"
            args += ["--trial-id", "test/1", "--preregistration-id", "test/1",
                     "--execution-kind", "SYNTHETIC-CONFORMANCE", "--timeout-seconds", "5",
                     "--bundle-dir", str(bundle)]
            result = subprocess.run(args, env=env, capture_output=True)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([], self.calls)
            paths = {"benchmark": "benchmark.json", "surfaces": "surfaces.json",
                     "specification": "specification.txt", "config": "config.json",
                     "model-evidence": "model-evidence", "plan": "plan.json",
                     "adapter-manifest": "adapter-manifest.json"}
            for key, value in inputs.items():
                self.assertEqual(value, (bundle / paths[key]).read_bytes())
            args = base + ["run"]
            for key, name in paths.items():
                args.extend(["--" + key, str(bundle / name)])
            missing = bundle / "missing" / "report.json"
            result = subprocess.run(args + ["--output", str(missing)], env=env, capture_output=True)
            self.assertEqual(2, result.returncode, result.stderr)
            self.assertEqual([], self.calls)
            out = bundle / "report.json"
            result = subprocess.run(args + ["--output", str(out)], env=env, capture_output=True)
            self.assertEqual(0, result.returncode, result.stderr)
            report = json.loads(out.read_bytes())
            self.assertEqual(1, report["exact_recovery_rate"])
            self.assertEqual(1, len(self.calls))
            prior = out.read_bytes()
            result = subprocess.run(args + ["--output", str(out)], env=env, capture_output=True)
            self.assertEqual(2, result.returncode)
            self.assertEqual(1, len(self.calls))
            self.assertEqual(prior, out.read_bytes())
            self.framing = "short"
            incomplete = bundle / "incomplete.json"
            result = subprocess.run(args + ["--output", str(incomplete)], env=env, capture_output=True)
            self.assertEqual(2, result.returncode, result.stderr)
            report = json.loads(incomplete.read_bytes())
            self.assertEqual("NOT-ASSESSABLE", report["status"])
            self.assertIsNone(report["exact_recovery_rate"])
            self.assertEqual("HTTP-FRAMING", report["rows"][0]["adapter_diagnostic"]["reason"])
            self.framing = "length"
            self.reply["choices"][0]["finish_reason"] = "length"
            self.reply["choices"][0]["message"]["content"] = None
            no_output = bundle / "no-output.json"
            result = subprocess.run(args + ["--output", str(no_output)], env=env, capture_output=True)
            self.assertEqual(0, result.returncode, result.stderr)
            report = json.loads(no_output.read_bytes())
            self.assertEqual("COMPUTED", report["status"])
            self.assertEqual(0, report["exact_recovery_rate"])
            self.assertEqual("INVALID-RESPONSE", report["rows"][0]["status"])
            self.assertEqual({"reason": "NO-OUTPUT", "finish_reason": "length", "http_status": 200},
                             report["rows"][0]["adapter_diagnostic"])
            self.status = 302
            redirected = bundle / "redirected.json"
            result = subprocess.run(args + ["--output", str(redirected)], env=env, capture_output=True)
            self.assertEqual(2, result.returncode, result.stderr)
            report = json.loads(redirected.read_bytes())
            self.assertIsNone(report["exact_recovery_rate"])
            self.assertEqual({"reason": "HTTP-STATUS", "finish_reason": None, "http_status": 302},
                             report["rows"][0]["adapter_diagnostic"])


    def test_http_framing(self):
        for framing in ("length", "chunked", "close"):
            self.framing = framing
            self.assertEqual(b"bad JSON", local.decode(self.cfg, self.req))
        for framing in ("short", "bad-chunk", "missing-final", "missing-crlf"):
            self.framing = framing
            with self.subTest(framing=framing), self.assertRaises(local.AdapterFailure) as caught:
                local.decode(self.cfg, self.req)
            self.assertEqual("HTTP-FRAMING", caught.exception.code)

    def test_generation_failures_and_sanitized_diagnostics(self):
        choice = self.reply["choices"][0]
        message = choice["message"]
        for finish, reason in (("length", "NO-OUTPUT"), ("stop", "NO-OUTPUT"),
                               ("tool_calls", "UNREQUESTED-TOOL"), ("content_filter", "CONTENT-FILTER")):
            choice["finish_reason"] = finish
            message["content"] = None
            content, info = local.decode_with_diagnostic(self.cfg, self.req)
            self.assertEqual(b"", content)
            self.assertEqual("INVALID-RESPONSE", trial.judge(content, {})[0])
            self.assertEqual(reason, info["reason"])
            self.assertEqual(finish, info["finish_reason"])
            self.assertEqual(info, local.parse_diagnostic(local.DIAGNOSTIC_PREFIX + local.json_bytes(info), "INVALID-RESPONSE"))
        choice["finish_reason"] = "private server text"
        with self.assertRaises(local.AdapterFailure) as caught:
            local.decode(self.cfg, self.req)
        self.assertEqual("API-FINISH", caught.exception.code)
        self.assertEqual("UNSUPPORTED", caught.exception.finish)
        self.assertEqual("DIAGNOSTIC-UNAVAILABLE", local.parse_diagnostic(b"secret", "ADAPTER-ERROR")["reason"])
        self.assertEqual("PARENT-TIMEOUT", local.parse_diagnostic(None, "TIMEOUT")["reason"])
