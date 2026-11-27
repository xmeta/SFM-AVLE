import itertools
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from sfm_avle_ref import paired_composition as comp
from sfm_avle_ref import paired_study as old_study
from sfm_avle_ref import decoder_trial as trial
from sfm_avle_ref import local_decoder as local
from sfm_avle_ref.cmr import canonicalize
from sfm_avle_ref.util import canonical_json


class CompositionTests(unittest.TestCase):
    def test_census_and_roundtrip(self):
        files = comp.build()
        self.assertEqual(files, comp.build())
        items = json.loads(files["benchmark.json"])["items"]
        self.assertEqual(96, len(items))
        self.assertEqual(96, len({canonical_json(canonicalize(x["cmr"])) for x in items}))
        expected = set(itertools.product(itertools.permutations("abc", 2),
                      ("chain", "converge"), (False, True), (False, True), (1, 2)))
        actual = Counter(((a["first_agent"], a["first_theme"]), a["pattern"],
                   a["negated_p1"], a["negated_p2"], a["possible_clause"])
                   for a in (i["generation_axes"] for i in items))
        self.assertEqual(dict.fromkeys(expected, 1), actual)
        for lang in comp.LANGUAGES:
            doc = json.loads(files[f"{lang}-surfaces.json"])
            self.assertEqual(trial.digest(files["benchmark.json"]), doc["benchmark_sha256"])
            self.assertEqual([i["id"] for i in items], [r["item_id"] for r in doc["items"]])
            self.assertEqual(96, len({r["surface"] for r in doc["items"]}))
            for item, row in zip(items, doc["items"]):
                self.assertEqual(canonicalize(item["cmr"]), canonicalize(comp.decode(lang, row["surface"])))
        self.assertEqual(288, len(json.loads(files["corpus-report.json"])["length_diagnostics"]))
        old_study.frozen_corpus()  # Old study still bound to its original manifest.

    def test_literal_examples_and_critical_mutations(self):
        # Aki possibly does not see Beni; Beni helps Chika.
        expected = {"schema": "sfm-avle-cmr/v1",
                    "entities": [{"id": x, "type": "entity"} for x in "abc"],
                    "propositions": [
                       {"id": "p1", "predicate": "see", "arguments": [
                           {"role": "agent", "ref": "a"}, {"role": "theme", "ref": "b"}],
                        "negated": True, "modality": "possible"},
                       {"id": "p2", "predicate": "help", "arguments": [
                           {"role": "agent", "ref": "b"}, {"role": "theme", "ref": "c"}],
                        "negated": False}],
                    "critical_features": ["negation", "modality"]}
        literals = {
            "ja": "アキがベニを見ない可能性がある。 ベニがチカを助ける。",
            "en": "It is possible that Aki does not see Beni. Beni helps Chika.",
            "mini": "a vek b - ? | b lum c + !"}
        for lang, surface in literals.items():
            self.assertEqual(expected, comp.decode(lang, surface))
            self.assertEqual(surface, comp.encode(lang, ("a", "b"), "chain", True, False, 1))
            for axes in [(("a","b"),"chain",False,False,1),
                         (("a","b"),"chain",True,True,1),
                         (("a","b"),"chain",True,False,2),
                         (("a","b"),"converge",True,False,1),
                         (("b","a"),"chain",True,False,1)]:
                self.assertNotEqual(canonicalize(expected), canonicalize(comp.decode(lang, comp.encode(lang,*axes))))
        for surface in ("a vek b - ? | b lum c + ?", "a vek b - ! | b lum c + !",
                        "a vek b - ? | b lum a + !", "a lum b - ? | b vek c + !",
                        "a vek b - ?", "a vek b - ? | b lum c + ! | c lum a + !"):
            with self.subTest(surface=surface), self.assertRaises(ValueError):
                comp.decode("mini", surface)

    def test_fresh_files_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/"corpus"
            comp.write_corpus(root)
            comp.verify_corpus(root)
            manifest = json.loads((root/"manifest.json").read_bytes())
            for name, sha in manifest["files"].items():
                self.assertEqual(sha, trial.digest((root/name).read_bytes()))
            with self.assertRaises(FileExistsError):
                comp.write_corpus(root)
            path = root/"mini-surfaces.json"
            path.write_bytes(path.read_bytes()+b" ")
            with self.assertRaises(ValueError):
                comp.verify_corpus(root)

    def test_existing_local_prepare_accepts_multi_proposition_gold(self):
        files = comp.build()
        cfg = {"schema": "sfm-avle-local-chat-config/v1", "host": "127.0.0.1",
               "port": 8080, "model_family": "fixture", "model_id": "fixture",
               "model_revision": "fixture", "temperature": 0, "max_tokens": 1024,
               "http_timeout_seconds": 2}
        for lang in comp.LANGUAGES:
            p,m = local.make_plan(cfg, local.json_bytes(cfg), b"synthetic evidence",
                    files["benchmark.json"], files[f"{lang}-surfaces.json"],
                    files[f"{lang}-specification.txt"], trial_id=f"fixture/{lang}",
                    preregistration_id="fixture", execution_kind="SYNTHETIC-CONFORMANCE",
                    timeout_seconds=5)
            plan, golds, surfaces, spec = trial.prepare(p, files["benchmark.json"],
                    files[f"{lang}-surfaces.json"], files[f"{lang}-specification.txt"],m)
            self.assertEqual(96, len(golds))
            self.assertEqual(set(golds),set(surfaces))
            self.assertEqual(comp.LANGUAGES[lang],plan["leu_id"])
            self.assertNotIn("pair-comp-000",spec)
