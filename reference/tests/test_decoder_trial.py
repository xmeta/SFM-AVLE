import copy
import json
import subprocess
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sfm_avle_ref.benchmarks import generate, generate_hidden, make_seed_package
from sfm_avle_ref.decoder_trial import (PROTOCOL, digest, judge, prepare as prepare_trial,
                                        run as run_trial, publish_report)
from sfm_avle_ref.util import sha256_json


def raw(obj):
    return json.dumps(obj, ensure_ascii=False).encode()


def manifest_for(plan):
    return raw({"schema": "sfm-avle-adapter-evidence/v1",
                **{key: plan[key] for key in ("adapter_id", "adapter_revision", "model_family", "model_id", "model_revision")},
                "model_config_sha256": sha256_json(plan["model_config"]),
                "artifacts": [{"artifact_id": role.lower(), "role": role, "sha256": digest(role.encode())}
                              for role in ("ADAPTER-CODE", "ADAPTER-CONFIG", "MODEL-REVISION-EVIDENCE")]})


def prepare(p, b, s, spec):
    return prepare_trial(p, b, s, spec, manifest_for(json.loads(p)))


def run(p, b, s, spec, adapter):
    return run_trial(p, b, s, spec, adapter, manifest_raw=manifest_for(json.loads(p)))


class DecoderTrialTests(unittest.TestCase):
    def fixture(self):
        benchmark = generate("KNOWN", seed=7, count=2)
        b = raw(benchmark)
        surfaces = raw({"schema": "sfm-avle-decoder-surfaces/v1", "leu_id": "toy/1",
                        "benchmark_sha256": digest(b), "items": [
                            {"item_id": item["id"], "surface": f"fixture-{i}"}
                            for i, item in enumerate(benchmark["items"])]})
        spec = b"Public toy syntax; fixture conformance only."
        plan = {"protocol_id": PROTOCOL, "trial_id": "trial/1", "leu_id": "toy/1",
                "model_family": "test-double", "model_id": "fixture", "model_revision": "1",
                "adapter_id": "python-fixture", "adapter_revision": "1", "preregistration_id": "fixture/1",
                "execution_kind": "SYNTHETIC-CONFORMANCE", "model_config": {"temperature": 0},
                "timeout_seconds": 5, "channel_scope": "TEXT-DECODER-ONLY",
                "benchmark_role": "PUBLIC-DEVELOPMENT", "benchmark_sha256": digest(b),
                "surface_sha256": digest(surfaces), "specification_sha256": digest(spec)}
        plan["adapter_manifest_sha256"] = digest(manifest_for(plan))
        return plan, b, surfaces, spec, benchmark

    def test_subprocess_and_no_gold_in_request(self):
        p, b, s, spec, bench = self.fixture()
        # Test double has fixed synthetic expected values, not a model execution.
        answers = {f"fixture-{i}": item["cmr"] for i, item in enumerate(bench["items"])}
        script = ("import json,sys\n"
                  "r=json.load(sys.stdin)\n"
                  "assert set(r)=={'schema','task','language_specification','surface'}\n"
                  "assert 'fixture' in r['surface']\n"
                  f"a={answers!r}\n"
                  "print(json.dumps({'status':'ok','cmr':a[r['surface']]}))")
        report = run(raw(p), b, s, spec, [sys.executable, "-c", script])
        self.assertEqual(1, report["exact_recovery_rate"])
        self.assertEqual("NONE", report["certification_effect"])
        self.assertEqual(2, report["counts"]["EXACT-MATCH"])
        self.assertEqual("SYNTHETIC-CONFORMANCE", report["plan"]["execution_kind"])

    def test_model_failure_vs_infrastructure(self):
        p, b, s, spec, _ = self.fixture()
        for script, status in [("print('invalid')", "INVALID-RESPONSE"),
                               ("print('{\"status\":\"abstain\"}')", "ABSTAIN")]:
            r = run(raw(p), b, s, spec, [sys.executable, "-c", script])
            self.assertEqual("COMPUTED", r["status"])
            self.assertEqual(0, r["exact_recovery_rate"])
            self.assertEqual(2, r["counts"][status])
        r = run(raw(p), b, s, spec, [sys.executable, "-c", "raise SystemExit(1)"])
        self.assertEqual("NOT-ASSESSABLE", r["status"])
        self.assertIsNone(r["exact_recovery_rate"])
        p["timeout_seconds"] = .01
        r = run(raw(p), b, s, spec, [sys.executable, "-c", "import time;time.sleep(1)"])
        self.assertEqual(2, r["counts"]["TIMEOUT"])
        self.assertIsNone(r["exact_recovery_rate"])

    def test_binding_and_hidden_rejection(self):
        p, b, s, spec, _ = self.fixture()
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            prepare(raw(p), b, s + b" ", spec)
        doc = json.loads(s)
        doc["items"].pop()
        p["surface_sha256"] = digest(raw(doc))
        with self.assertRaisesRegex(ValueError, "item set"):
            prepare(raw(p), b, raw(doc), spec)
        hidden = raw(generate_hidden("KNOWN", seed_package=make_seed_package(seed=1, nonce_hex="a"*64), count=2))
        p["benchmark_sha256"] = digest(hidden)
        with self.assertRaisesRegex(ValueError, "hidden data prohibited"):
            prepare(raw(p), hidden, raw(doc), spec)

    def test_strict_semantics_and_invalid_json(self):
        _, _, _, _, bench = self.fixture()
        gold = bench["items"][0]["cmr"]
        variant = copy.deepcopy(gold)
        variant["propositions"][0]["negated"] = int(variant["propositions"][0]["negated"])
        self.assertEqual("INVALID-RESPONSE", judge(raw({"status": "ok", "cmr": variant}), gold)[0])
        variant = copy.deepcopy(gold)
        variant["propositions"][0]["arguments"][1]["value"] = True
        self.assertEqual("NONMATCH", judge(raw({"status": "ok", "cmr": variant}), gold)[0])
        for text in (b'{"status":"ok","status":"abstain"}', b'null', b'NaN', b'{"x":1e999}'):
            self.assertEqual("INVALID-RESPONSE", judge(text, gold)[0])


    def cli_fixture(self, directory, plan, benchmark, surfaces, spec, script):
        root = Path(directory)
        files = {"plan": raw(plan), "benchmark": benchmark, "surfaces": surfaces,
                 "specification": spec, "adapter-manifest": manifest_for(plan)}
        args = [sys.executable, "-m", "sfm_avle_ref.decoder_trial"]
        for name, data in files.items():
            path = root / name
            path.write_bytes(data)
            args.extend(["--" + name, str(path)])
        out = root / "report.json"
        args.extend(["--output", str(out), "--adapter", sys.executable, "-c", script])
        env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
        return args, out, env

    def test_unicode_scalar_and_cli_preserves_all_rows(self):
        p, b, s, spec, bench = self.fixture()
        invalid_responses = []
        for key in ("metadata", "predicate", "key"):
            cmr = copy.deepcopy(bench["items"][0]["cmr"])
            if key == "metadata":
                cmr["metadata"] = {"x": "\ud800"}
            elif key == "predicate":
                cmr["propositions"][0]["predicate"] = "\ud800"
            else:
                cmr["metadata"] = {"\ud800": "x"}
            invalid = json.dumps({"status": "ok", "cmr": cmr}).encode()
            self.assertEqual(("INVALID-RESPONSE", None), judge(invalid, bench["items"][0]["cmr"]))
            invalid_responses.append(invalid)
        good = {"status": "ok", "cmr": bench["items"][1]["cmr"]}
        for invalid in invalid_responses:
            script = ("import sys,json\nr=json.load(sys.stdin)\n"
                      f"sys.stdout.buffer.write({invalid!r} if r['surface']=='fixture-0' else {raw(good)!r})")
            with tempfile.TemporaryDirectory() as directory:
                args, out, env = self.cli_fixture(directory, p, b, s, spec, script)
                result = subprocess.run(args, env=env, capture_output=True)
                self.assertEqual(0, result.returncode, result.stderr)
                report = json.loads(out.read_bytes())
                self.assertEqual(.5, report["exact_recovery_rate"])
                self.assertEqual(2, len(report["rows"]))
                self.assertEqual("INVALID-RESPONSE", report["rows"][0]["status"])
                self.assertEqual(invalid, bytes.fromhex(report["rows"][0]["stdout_hex"]))
                self.assertEqual(digest(invalid), report["rows"][0]["stdout_sha256"])
                previous = out.read_bytes()
                result = subprocess.run(args, env=env, capture_output=True)
                self.assertEqual(2, result.returncode)
                self.assertEqual(previous, out.read_bytes())

    def test_invalid_input_unicode_before_adapter(self):
        p, b, s, spec, _ = self.fixture()
        p["extra"] = {"\ud800": "bad"}
        with patch("sfm_avle_ref.decoder_trial.subprocess.run") as launch:
            with self.assertRaises(UnicodeError):
                run_trial(json.dumps(p).encode(), b, s, spec, ["unused"], manifest_raw=manifest_for(p))
            launch.assert_not_called()

    def test_contradictory_public_labels_and_missing_identity(self):
        p, _, s, spec, bench = self.fixture()
        hidden = generate_hidden("KNOWN", seed_package=make_seed_package(seed=1, nonce_hex="a"*64), count=2)
        hidden.update(benchmark_role="PUBLIC-DEVELOPMENT", seed_commitment_sha256=None)
        cases = [hidden]
        for key in ("split_id", "seed", "seed_commitment_sha256", "generator_id", "generator_version", "generator"):
            candidate = copy.deepcopy(bench)
            candidate.pop(key)
            cases.append(candidate)
        for key, value in (("split_id", "hidden-certification"), ("seed", None), ("seed", True),
                           ("generator", "wrong/1")):
            candidate = copy.deepcopy(bench)
            candidate[key] = value
            cases.append(candidate)
        for candidate in cases:
            candidate["content_sha256"] = sha256_json({k: v for k, v in candidate.items() if k != "content_sha256"})
            b = raw(candidate)
            surfaces = json.loads(s)
            surfaces["benchmark_sha256"] = digest(b)
            sb = raw(surfaces)
            plan = dict(p, benchmark_sha256=digest(b), surface_sha256=digest(sb))
            with self.subTest(candidate=candidate), patch("sfm_avle_ref.decoder_trial.subprocess.run") as launch:
                with self.assertRaises(ValueError):
                    run(raw(plan), b, sb, spec, ["unused"])
                launch.assert_not_called()

    def test_manifest_binding_and_reference_identity(self):
        p, b, s, spec, _ = self.fixture()
        m = manifest_for(p)
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            prepare_trial(raw(p), b, s, spec, m + b" ")
        wrong = json.loads(m)
        wrong["model_revision"] = "wrong"
        wrong = raw(wrong)
        with self.assertRaisesRegex(ValueError, "model_revision mismatch"):
            prepare_trial(raw(dict(p, adapter_manifest_sha256=digest(wrong))), b, s, spec, wrong)
        report = run(raw(p), b, s, spec, [sys.executable, "-c", "print('invalid')"])
        self.assertEqual(digest(m), report["adapter_manifest_sha256"])
        self.assertEqual(digest(b), report["input_sha256"]["benchmark"])
        from sfm_avle_ref.certification import implementation_source_sha256
        self.assertEqual(implementation_source_sha256(Path(__file__).resolve().parents[2]),
                         report["reference_source_sha256"])
        self.assertIn("execution_commit", report["execution_environment"])
        self.assertEqual("DECLARED-DIGESTS-NOT-CHECKED-AGAINST-ARTIFACT-BYTES", report["adapter_artifact_verification"])

    def test_atomic_publish_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "report.json"
            with patch("sfm_avle_ref.decoder_trial.os.link", side_effect=OSError("failure")):
                with self.assertRaises(OSError):
                    publish_report(out, {"status": "COMPUTED"})
            self.assertFalse(out.exists())
            self.assertEqual([], list(Path(directory).iterdir()))
            publish_report(out, {"status": "COMPUTED"})
            with self.assertRaises(FileExistsError):
                publish_report(out, {"status": "NOT-ASSESSABLE"})
            self.assertEqual({"status": "COMPUTED"}, json.loads(out.read_bytes()))
