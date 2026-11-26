import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

from sfm_avle_ref.benchmarks import generate, generate_hidden, make_seed_package
from sfm_avle_ref.decoder_trial import PROTOCOL, digest, judge, prepare, run
from sfm_avle_ref.util import sha256_json


def raw(obj):
    return json.dumps(obj, ensure_ascii=False).encode()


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
