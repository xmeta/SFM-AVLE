import itertools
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
            rows.append({"item_id": ident, "status": status, "gold": golds[ident], "surface": surfaces[ident],
                         "request_sha256": trial.digest(req)})
        return {"plan_sha256": trial.digest(plan_raw), "plan": plan,
                "reference_source_sha256": plan["prepared_reference_source_sha256"],
                "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE", "n_planned": 48,
                "status": "NOT-ASSESSABLE" if fail else "COMPUTED", "rows": rows,
                "counts": counts, "exact_recovery_rate": None if fail else counts["EXACT-MATCH"] / 48}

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
