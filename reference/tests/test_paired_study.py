import itertools
import copy
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sfm_avle_ref import paired_study as study
from sfm_avle_ref import local_decoder as local
from sfm_avle_ref import decoder_trial as trial


class PairedStudyTests(unittest.TestCase):
    def fixture(self):
        cfg = {"schema": "sfm-avle-local-chat-config/v1", "host": "127.0.0.1", "port": 8080,
               "model_family": "fixture", "model_id": "fixture", "model_revision": "fixture",
               "temperature": 0, "max_tokens": 128, "http_timeout_seconds": 2}
        return study.prepare_files(local.json_bytes(cfg), b"synthetic model evidence",
                                   study_id="fixture", preregistration_id="fixture/1",
                                   execution_kind="SYNTHETIC-CONFORMANCE", timeout_seconds=5,
                                   order=["mini", "ja", "en"])

    def fake_report(self, plan_raw, benchmark, surface_raw, spec_raw, manifest, *unused, fail=False):
        plan, golds, surfaces, spec = trial.prepare(plan_raw, benchmark, surface_raw, spec_raw, manifest)
        lang = plan["trial_id"].split("/")[-1]
        statuses = ["EXACT-MATCH", "NONMATCH", "ABSTAIN", "INVALID-RESPONSE", "TIMEOUT", "ADAPTER-ERROR"]
        counts = dict.fromkeys(statuses, 0)
        rows = []
        for i, ident in enumerate(sorted(golds)):
            if fail and i == 0:
                status = "ADAPTER-ERROR"
            else:
                status = "EXACT-MATCH" if i < {"mini": 48, "ja": 24, "en": 12}[lang] else "NONMATCH"
            counts[status] += 1
            req = (local.canonical_json(trial.request_for(surfaces[ident], spec)) + "\n").encode("utf-8")
            decoded = copy.deepcopy(golds[ident])
            if status == "NONMATCH":
                decoded["propositions"][0]["negated"] = not decoded["propositions"][0]["negated"]
            if status == "ADAPTER-ERROR":
                decoded, raw, rc = None, b"", 2
            else:
                raw, rc = local.json_bytes({"status": "ok", "cmr": decoded}), 0
            rows.append({"item_id": ident, "status": status, "gold": golds[ident], "surface": surfaces[ident],
                         "request_sha256": trial.digest(req), "returncode": rc, "decoded_cmr": decoded,
                         "stdout_hex": raw.hex(), "stdout_bytes": len(raw), "stdout_sha256": trial.digest(raw),
                         "stderr_bytes": 0, "stderr_sha256": trial.digest(b"")})
        files = self.fixture()
        reference = plan["prepared_reference_source_sha256"]
        return {"protocol_id": trial.PROTOCOL, "plan_sha256": trial.digest(plan_raw), "plan": plan,
                "input_sha256": {"plan": trial.digest(plan_raw), "benchmark": trial.digest(benchmark),
                                 "surfaces": trial.digest(surface_raw), "specification": trial.digest(spec_raw),
                                 "adapter_manifest": trial.digest(manifest)},
                "adapter_manifest_sha256": trial.digest(manifest), "adapter_manifest": trial.parse_json(manifest),
                "execution_environment": {"reference_source_sha256": reference},
                "local_adapter_evidence": {"status": "LOCAL-FILE-DIGESTS-MATCHED",
                    "scope": "adapter module/config/model-evidence file bytes checked; server identity and weights not verified",
                    "config_sha256": trial.digest(files["config.json"]),
                    "model_evidence_sha256": trial.digest(files["model-evidence"]),
                    "prompt_sha256": trial.digest(local.SYSTEM.encode("utf-8")),
                    "endpoint_policy": "NUMERIC-LOOPBACK-ONLY-NO-REDIRECT", "server_model_echo_required": True,
                    "prepared_reference_source_sha256": reference},
                "reference_source_sha256": plan["prepared_reference_source_sha256"],
                "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE", "n_planned": 48,
                "status": "NOT-ASSESSABLE" if fail else "COMPUTED", "rows": rows,
                "counts": counts, "exact_recovery_rate": None if fail else counts["EXACT-MATCH"] / 48,
                "server_reported_usage": local.summarize_usage(rows,48)}

    def test_golden_manifest_and_full_factorial(self):
        files = study.frozen_corpus()
        self.assertEqual(study.GOLDEN_MANIFEST_SHA256, trial.digest(files["manifest.json"]))
        archive = Path(__file__).resolve().parents[1] / "fixtures/PAIR-REL-1.0.0-manifest.json"
        self.assertEqual(files["manifest.json"], archive.read_bytes())
        items = json.loads(files["benchmark.json"])["items"]
        expected = {(a, b, p, n, m) for a, b in itertools.permutations(("a", "b", "c"), 2)
                    for p, n, m in itertools.product(("see", "help"), (False, True), ("asserted", "possible"))}
        axes = [i["generation_axes"] for i in items]
        self.assertEqual(expected, {(x["agent"], x["theme"], x["predicate"], x["negated"], x["modality"]) for x in axes})
        self.assertEqual(len(expected), len(axes))

    def test_plan_binding_and_no_execution_on_tamper(self):
        files = self.fixture()
        with tempfile.TemporaryDirectory() as d:
            bundle, out = Path(d) / "bundle", Path(d) / "out"
            study.write_bundle(bundle, files)
            sha = trial.digest(files[study.MANIFEST])
            manifest, _ = study.verify_bundle(bundle, sha)
            self.assertEqual(["mini", "ja", "en"], manifest["arm_order"])
            self.assertEqual(144, manifest["policy"]["max_adapter_launches"])
            self.assertEqual(18432, manifest["max_requested_completion_tokens"])
            with patch.object(local, "run_local") as launch:
                for name in ("en-plan.json", "config.json", "ja-surfaces.json", study.MANIFEST):
                    path = bundle / name
                    path.write_bytes(files[name] + b" ")
                    with self.assertRaises(ValueError):
                        study.run_study(bundle, sha, out)
                    launch.assert_not_called()
                    self.assertFalse(out.exists())
                    path.write_bytes(files[name])
            with self.assertRaises(ValueError):
                study.verify_bundle(bundle, "0" * 64)

    def test_paired_complete_summary(self):
        files = self.fixture()
        with tempfile.TemporaryDirectory() as d:
            bundle, out = Path(d) / "bundle", Path(d) / "out"
            study.write_bundle(bundle, files)
            with patch.object(local, "run_local", side_effect=self.fake_report) as launch:
                result = study.run_study(bundle, trial.digest(files[study.MANIFEST]), out)
            self.assertEqual(3, launch.call_count)
            self.assertEqual(["mini", "ja", "en"], result["started_arms"])
            self.assertEqual({"ja": .5, "en": .25, "mini": 1}, result["arm_rates"])
            self.assertEqual("COMPUTED", result["status"])
            pair = result["paired_comparisons"][0]
            self.assertEqual({"both_match": 12, "a_only": 12, "b_only": 0, "neither_match": 24}, pair["counts"])
            self.assertEqual(.25, pair["exact_recovery_difference_a_minus_b"])
            for lang, sha in result["arm_report_sha256"].items():
                self.assertEqual(sha, trial.digest((out / f"{lang}-report.json").read_bytes()))
            with self.assertRaises(FileExistsError):
                study.run_study(bundle, trial.digest(files[study.MANIFEST]), out)

    def test_infrastructure_failure_stops_comparison(self):
        files = self.fixture()
        with tempfile.TemporaryDirectory() as d:
            bundle, out = Path(d) / "bundle", Path(d) / "out"
            study.write_bundle(bundle, files)
            with patch.object(local, "run_local", side_effect=lambda *args: self.fake_report(*args, fail=True)) as launch:
                result = study.run_study(bundle, trial.digest(files[study.MANIFEST]), out)
            self.assertEqual(1, launch.call_count)
            self.assertEqual("NOT-ASSESSABLE", result["status"])
            self.assertIsNone(result["paired_comparisons"])
            self.assertEqual(["ja", "en"], result["not_started_arms"])
            self.assertEqual("ARM-NOT-ASSESSABLE", result["failure"]["reason"])
            self.assertTrue((out / "mini-report.json").exists())

    def test_golden_change_rejected(self):
        files = study.frozen_corpus()
        files["manifest.json"] += b" "
        with patch.object(study.corpus, "build", return_value=files):
            with self.assertRaisesRegex(ValueError, "golden manifest mismatch"):
                study.frozen_corpus()

    def test_file_bytes_must_match_golden_manifest(self):
        files = study.frozen_corpus()
        files["ja-surfaces.json"] += b" "
        with patch.object(study.corpus, "build", return_value=files):
            with self.assertRaisesRegex(ValueError, "golden corpus file digest mismatch"):
                study.frozen_corpus()


    def test_negative_observation_and_provenance(self):
        files = self.fixture()
        lang = "mini"
        args = (files[f"{lang}-plan.json"], files["benchmark.json"], files[f"{lang}-surfaces.json"],
                files[f"{lang}-specification.txt"], files[f"{lang}-adapter-manifest.json"])
        valid = self.fake_report(*args)
        self.assertTrue(study.validate_report(valid, lang, files)[0])
        def bad_raw(r):
            raw = b"bad JSON"
            r["rows"][0].update(stdout_hex=raw.hex(), stdout_bytes=len(raw),
                                stdout_sha256=trial.digest(raw), decoded_cmr=None)
        mutations = [bad_raw,
                     lambda r: r["rows"][0].update(stdout_sha256="0"*64),
                     lambda r: r["rows"][0].update(returncode=2),
                     lambda r: r["rows"][0].update(decoded_cmr=None),
                     lambda r: r.update(adapter_manifest_sha256="0"*64),
                     lambda r: r["adapter_manifest"].update(adapter_id="wrong"),
                     lambda r: r["input_sha256"].update(benchmark="0"*64),
                     lambda r: r["local_adapter_evidence"].update(config_sha256="0"*64)]
        for mutation in mutations:
            altered = copy.deepcopy(valid)
            mutation(altered)
            with self.assertRaises(ValueError):
                study.validate_report(altered, lang, files)
        with tempfile.TemporaryDirectory() as d:
            bundle, out = Path(d)/"bundle", Path(d)/"out"
            study.write_bundle(bundle, files)
            altered = copy.deepcopy(valid)
            bad_raw(altered)
            with patch.object(local, "run_local", return_value=altered) as launch:
                result = study.run_study(bundle, trial.digest(files[study.MANIFEST]), out)
            self.assertEqual(1, launch.call_count)
            self.assertEqual("NOT-ASSESSABLE", result["status"])
            self.assertIsNone(result["paired_comparisons"])
            self.assertEqual({}, result["arm_report_sha256"])
            self.assertEqual(trial.digest((out/"mini-unverified-report.json").read_bytes()),
                             result["unverified_arm_report_sha256"]["mini"])

    def test_oversized_and_infrastructure_observation(self):
        raw = b"x" * (trial.MAX_RESPONSE_BYTES + 1)
        row = {"status":"INVALID-RESPONSE", "returncode":0, "decoded_cmr":None,
               "stdout_bytes":len(raw), "stdout_sha256":trial.digest(raw), "stdout_hex":None,
               "stderr_bytes":0, "stderr_sha256":trial.digest(b"")}
        self.assertEqual("OVERSIZED-ORIGINAL-NOT-RETAINED", study.verify_observation(row, {}))
        with self.assertRaises(ValueError):
            study.verify_observation(dict(row, status="EXACT-MATCH"), {})
        with self.assertRaises(ValueError):
            study.verify_observation(dict(row, stdout_bytes=3), {})
        with self.assertRaises(ValueError):
            study.verify_observation(dict(row, status="TIMEOUT"), {})
        with self.assertRaises(ValueError):
            study.verify_observation(dict(row, status="ADAPTER-ERROR"), {})

    def test_cli_real_loopback_full_and_failed_study(self):
        self.exercise_loopback(study.corpus.CORPUS_ID, 48)

    def test_cli_real_loopback_composition_full_and_failed_study(self):
        self.exercise_loopback(study.composition.CORPUS_ID, 96)

    def exercise_loopback(self, corpus_id, population):
        # This server uses gold exclusively as a test double, never as model evidence.
        protocol, pin_expected, _, _, loader = study.corpus_contract(corpus_id)
        files = loader()
        golds = {item["id"]: item["cmr"] for item in json.loads(files["benchmark.json"])["items"]}
        expected = []
        for lang in ("mini", "ja", "en"):
            spec = files[f"{lang}-specification.txt"].decode()
            rows = sorted(json.loads(files[f"{lang}-surfaces.json"])["items"], key=lambda r:r["item_id"])
            for i, row in enumerate(rows):
                req = trial.request_for(row["surface"], spec)
                good = i < {"mini":population,"ja":population//2,"en":population//4}[lang]
                answer = local.json_bytes({"status":"ok","cmr":golds[row["item_id"]]}).decode() if good else "invalid"
                expected.append((req, answer))
        calls = []
        fail_at = [None]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                req = json.loads(payload["messages"][1]["content"])
                index = len(calls)
                calls.append((self.path, req, payload["model"]))
                if index == fail_at[0]:
                    self.send_response(503)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                answer = expected[index][1]
                body = local.json_bytes({"model":"fixture","usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15},"choices":[{"finish_reason":"stop",
                    "message":{"role":"assistant","content":answer}}]})
                self.send_response(200)
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = {"schema":"sfm-avle-local-chat-config/v1","host":"127.0.0.1","port":server.server_port,
                   "model_family":"fixture","model_id":"fixture","model_revision":"fixture",
                   "temperature":0,"max_tokens":128,"http_timeout_seconds":5}
            config, evidence = root/"config.json", root/"evidence"
            config.write_bytes(local.json_bytes(cfg))
            evidence.write_bytes(b"synthetic loopback test double")
            env = {**os.environ, "PYTHONPATH":str(Path(__file__).resolve().parents[1])}
            cmd = [sys.executable,"-m","sfm_avle_ref.paired_study"]
            bundle = root/"bundle"
            result = subprocess.run(cmd+["prepare","--config",str(config),"--model-evidence",str(evidence),
                "--study-id","e2e","--preregistration-id","fixture","--execution-kind","SYNTHETIC-CONFORMANCE",
                "--timeout-seconds","10","--order","mini","ja","en","--corpus-id",corpus_id,"--bundle",str(bundle)],
                env=env,capture_output=True,timeout=120)
            self.assertEqual(0,result.returncode,result.stderr)
            pin = result.stdout.decode().strip()
            common = ["--bundle",str(bundle),"--study-sha256",pin]
            result = subprocess.run(cmd+["verify"]+common,env=env,capture_output=True,timeout=120)
            self.assertEqual(0,result.returncode,result.stderr)
            self.assertEqual([],calls)
            manifest = json.loads((bundle/study.MANIFEST).read_bytes())
            self.assertEqual(protocol,manifest["protocol_id"])
            self.assertEqual(pin_expected,manifest["corpus_manifest_sha256"])
            self.assertEqual(population*3,manifest["policy"]["max_adapter_launches"])
            self.assertEqual(population*3*128,manifest["max_requested_completion_tokens"])
            for failure in (False,True):
                calls.clear()
                fail_at[0] = population if failure else None
                out = root/("failed" if failure else "complete")
                result = subprocess.run(cmd+["run"]+common+["--output-directory",str(out)],
                                      env=env,capture_output=True,timeout=240)
                self.assertEqual(2 if failure else 0,result.returncode,result.stderr)
                summary = json.loads((out/"study-report.json").read_bytes())
                n = population*2 if failure else population*3
                self.assertEqual([("/v1/chat/completions",x[0],"fixture") for x in expected[:n]],calls)
                self.assertEqual("NOT-ASSESSABLE" if failure else "COMPUTED",summary["status"])
                self.assertEqual(["mini","ja"] if failure else ["mini","ja","en"],summary["started_arms"])
                self.assertEqual(["en"] if failure else [],summary["not_started_arms"])
                for lang, sha in summary["arm_report_sha256"].items():
                    raw = (out/f"{lang}-report.json").read_bytes()
                    self.assertEqual(sha,trial.digest(raw))
                    self.assertEqual(population,len(json.loads(raw)["rows"]))
                self.assertEqual(pin,summary["study_manifest_sha256"])
                self.assertEqual(1,summary["arm_rates"]["mini"])
                usage = summary["server_reported_usage"]
                self.assertEqual(population,usage["mini"]["coverage"]["REPORTED"])
                self.assertEqual(population*15,usage["mini"]["reported_token_sums"]["total_tokens"])
                self.assertTrue(usage["mini"]["all_planned_usage_reported"])
                self.assertEqual(population-(1 if failure else 0),usage["ja"]["coverage"]["REPORTED"])
                self.assertEqual(not failure,usage["ja"]["all_planned_usage_reported"])
                self.assertEqual(None if failure else population*15,
                                 None if usage["en"] is None else usage["en"]["reported_token_sums"]["total_tokens"])
                if failure:
                    self.assertIsNone(summary["paired_comparisons"])
                    self.assertFalse((out/"en-report.json").exists())
                    ja = json.loads((out/"ja-report.json").read_bytes())
                    self.assertEqual("ADAPTER-ERROR",ja["rows"][0]["status"])
                    self.assertEqual(503,ja["rows"][0]["adapter_diagnostic"]["http_status"])
                else:
                    self.assertEqual({"ja":.5,"en":.25,"mini":1},summary["arm_rates"])
                    self.assertEqual({"both_match":population//4,"a_only":population//4,"b_only":0,"neither_match":population//2},
                                     summary["paired_comparisons"][0]["counts"])
                    self.assertEqual(3,len(summary["paired_comparisons"]))
                    self.assertEqual(population,summary["paired_comparisons"][0]["n"])
                    self.assertEqual(.25,summary["paired_comparisons"][0]["exact_recovery_difference_a_minus_b"])
                    self.assertEqual(population,len(summary["paired_comparisons"][0]["paired_rows"]))

    def test_composition_identity_and_tamper(self):
        old = self.fixture()
        files = study.prepare_files(old["config.json"],old["model-evidence"],
            study_id="composition",preregistration_id="fixture",execution_kind="SYNTHETIC-CONFORMANCE",
            timeout_seconds=5,order=["mini","ja","en"],corpus_id=study.composition.CORPUS_ID)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            bundle=root/"bundle"
            study.write_bundle(bundle,files)
            pin=trial.digest(files[study.MANIFEST])
            manifest,_=study.verify_bundle(bundle,pin)
            self.assertEqual(study.COMP_PROTOCOL,manifest["protocol_id"])
            self.assertEqual(study.COMP_PIN,manifest["corpus_manifest_sha256"])
            self.assertEqual(288,manifest["policy"]["max_adapter_launches"])
            with patch.object(local,"run_local") as launch:
                for name in ("mini-surfaces.json","en-plan.json","config.json"):
                    path=bundle/name
                    path.write_bytes(files[name]+b" ")
                    with self.assertRaises(ValueError):
                        study.run_study(bundle,pin,root/"out")
                    path.write_bytes(files[name])
                changed=json.loads(files[study.MANIFEST])
                changed["protocol_id"]=study.PROTOCOL
                raw=local.json_bytes(changed)
                (bundle/study.MANIFEST).write_bytes(raw)
                with self.assertRaises(ValueError):
                    study.run_study(bundle,trial.digest(raw),root/"out")
                launch.assert_not_called()
                self.assertFalse((root/"out").exists())
        with self.assertRaises(ValueError):
            study.corpus_contract("arbitrary")
        with patch.object(study.composition,"build",return_value=dict(study.frozen_composition(),**{"manifest.json":b"{}"})):
            with self.assertRaisesRegex(ValueError,"golden manifest mismatch"):
                study.frozen_composition()


    def test_required_usage_summary(self):
        files = self.fixture()
        lang = "mini"
        args = (files[f"{lang}-plan.json"], files["benchmark.json"], files[f"{lang}-surfaces.json"],
                files[f"{lang}-specification.txt"], files[f"{lang}-adapter-manifest.json"])
        report = self.fake_report(*args)
        # One authentic projected usage record, other records unverified.
        row = report["rows"][0]
        diag = {"reason":"CONTENT","finish_reason":"stop","http_status":200,
                "usage_status":"REPORTED","usage":{"prompt_tokens":10,"completion_tokens":5,"total_tokens":15}}
        raw = local.DIAGNOSTIC_PREFIX + local.json_bytes(diag)
        row.update(adapter_diagnostic=diag,stderr_bytes=len(raw),stderr_sha256=trial.digest(raw))
        report["server_reported_usage"]=local.summarize_usage(report["rows"],48)
        self.assertEqual(1,report["server_reported_usage"]["coverage"]["REPORTED"])
        self.assertTrue(study.validate_report(report,lang,files)[0])
        for mutate in (
            lambda r:r.pop("server_reported_usage"),
            lambda r:r.update(server_reported_usage=None),
            lambda r:r["server_reported_usage"]["coverage"].update(REPORTED=2),
            lambda r:r["server_reported_usage"]["reported_token_sums"].update(total_tokens=999),
            lambda r:r["server_reported_usage"].update(n_planned=49),
            lambda r:r["server_reported_usage"].update(all_planned_usage_reported=True),
            lambda r:r["rows"][0].update(stderr_sha256="0"*64),
        ):
            modified=copy.deepcopy(report)
            mutate(modified)
            with self.assertRaisesRegex(ValueError,"server-reported usage summary mismatch"):
                study.validate_report(modified,lang,files)
        report["rows"][0]["stderr_sha256"]="0"*64
        report["server_reported_usage"]=local.summarize_usage(report["rows"],48)
        self.assertEqual(48,report["server_reported_usage"]["coverage"]["UNVERIFIED"])
        self.assertIsNone(report["server_reported_usage"]["reported_token_sums"])
        self.assertTrue(study.validate_report(report,lang,files)[0])
