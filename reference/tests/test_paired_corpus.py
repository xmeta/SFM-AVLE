import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from sfm_avle_ref import paired_corpus as corpus
from sfm_avle_ref import decoder_trial as trial
from sfm_avle_ref import local_decoder as local
from sfm_avle_ref.cmr import canonicalize
from sfm_avle_ref.util import canonical_json


class PairedCorpusTests(unittest.TestCase):
    def test_complete_balanced_population_and_exact_pairs(self):
        files = corpus.build()
        self.assertEqual(files, corpus.build())
        benchmark = json.loads(files["benchmark.json"])
        items = benchmark["items"]
        self.assertEqual(48, len(items))
        self.assertEqual(48, len({canonical_json(canonicalize(i["cmr"])) for i in items}))
        self.assertEqual({8}, set(Counter((i["generation_axes"]["agent"], i["generation_axes"]["theme"]) for i in items).values()))
        self.assertEqual({12}, set(Counter((i["generation_axes"]["negated"], i["generation_axes"]["modality"]) for i in items).values()))
        for lang in corpus.LANGUAGES:
            surfaces = json.loads(files[f"{lang}-surfaces.json"])
            self.assertEqual(trial.digest(files["benchmark.json"]), surfaces["benchmark_sha256"])
            self.assertEqual([i["id"] for i in items], [r["item_id"] for r in surfaces["items"]])
            self.assertEqual(48, len({r["surface"] for r in surfaces["items"]}))
            for item, row in zip(items, surfaces["items"]):
                self.assertEqual(canonical_json(canonicalize(item["cmr"])),
                                 canonical_json(canonicalize(corpus.decode(lang, row["surface"]))))
        report = json.loads(files["corpus-report.json"])
        self.assertEqual(144, len(report["length_diagnostics"]))
        self.assertEqual("NOT-A-MODEL-EVALUATION", report["score_status"])

    def test_semantic_mutations(self):
        for lang in corpus.LANGUAGES:
            baseline = corpus.decode(lang, corpus.encode(lang, "a", "b", "see", False, False))
            for args in (("b", "a", "see", False, False), ("a", "b", "help", False, False),
                         ("a", "b", "see", True, False), ("a", "b", "see", False, True)):
                self.assertNotEqual(canonical_json(baseline), canonical_json(corpus.decode(lang, corpus.encode(lang, *args))))
            with self.assertRaises(ValueError):
                corpus.decode(lang, "invalid expression")
            with self.assertRaises(ValueError):
                corpus.encode(lang, "a", "a", "see", False, False)
        # Explicit examples do not derive expected text from encode().
        self.assertEqual("It is possible that Aki does not see Beni.", corpus.encode("en", "a", "b", "see", True, True))
        self.assertEqual("アキがベニを見ない可能性がある。", corpus.encode("ja", "a", "b", "see", True, True))
        self.assertEqual("a vek b - ?", corpus.encode("mini", "a", "b", "see", True, True))

    def test_manifest_and_tamper_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "corpus"
            corpus.write_corpus(path)
            corpus.verify_corpus(path)
            manifest = json.loads((path / "manifest.json").read_bytes())
            for name, sha in manifest["files"].items():
                self.assertEqual(sha, trial.digest((path / name).read_bytes()))
            with self.assertRaises(FileExistsError):
                corpus.write_corpus(path)
            p = path / "ja-surfaces.json"
            p.write_bytes(p.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "bytes mismatch"):
                corpus.verify_corpus(path)

    def test_existing_local_prepare_accepts_all_arms(self):
        files = corpus.build()
        cfg = {"schema": "sfm-avle-local-chat-config/v1", "host": "127.0.0.1", "port": 8080,
               "model_family": "fixture", "model_id": "fixture", "model_revision": "fixture",
               "temperature": 0, "max_tokens": 1024, "http_timeout_seconds": 2}
        for lang in corpus.LANGUAGES:
            p, m = local.make_plan(cfg, local.json_bytes(cfg), b"synthetic evidence",
                    files["benchmark.json"], files[f"{lang}-surfaces.json"], files[f"{lang}-specification.txt"],
                    trial_id=f"fixture/{lang}", preregistration_id="fixture",
                    execution_kind="SYNTHETIC-CONFORMANCE", timeout_seconds=5)
            plan, golds, surfaces, spec = trial.prepare(p, files["benchmark.json"], files[f"{lang}-surfaces.json"],
                                                       files[f"{lang}-specification.txt"], m)
            self.assertEqual(48, len(golds))
            self.assertEqual(set(golds), set(surfaces))
            self.assertEqual(corpus.LANGUAGES[lang], plan["leu_id"])
            self.assertNotIn("pair-rel-000", spec)
