"""PAIR-COMP cloud contract tests. All transport and model output are synthetic."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from sfm_avle_ref import decoder_trial as trial
from sfm_avle_ref import local_decoder as local
from sfm_avle_ref import openrouter_study as remote
from sfm_avle_ref import paired_composition as comp
import test_openrouter_study as fixtures
from test_openrouter_study import fixture_config, fixture_envelope, http_response, frozen_request


class CompositionCloudTests(unittest.TestCase):
    def prepare(self, root, **kwargs):
        files = remote.prepare_files(local.json_bytes(fixture_config()), b"synthetic fixture evidence",
            study_id="comp-fixture", preregistration_id="fixture-registration", timeout_seconds=10,
            order=["mini","ja","en"], schedule="same-utc-day", corpus_id=comp.CORPUS_ID, **kwargs)
        bundle = root / "study"
        remote.paired.write_bundle(bundle, files)
        return bundle, trial.digest(files[remote.MANIFEST]), files

    def test_pinned_original_and_egress_boundary(self):
        files = remote.frozen_files(comp.CORPUS_ID)
        self.assertEqual(remote.COMP_PIN, trial.digest(files["manifest.json"]))
        spec = files["mini-specification.txt"].decode()
        rows = json.loads(files["mini-surfaces.json"])["items"]
        req = trial.request_for(rows[0]["surface"], spec)
        start = datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        params = dict(ack_public_cloud=True, language="mini", corpus_id=comp.CORPUS_ID,
                      quota_requested_at=start.isoformat(), arm_started_at=start.isoformat())
        with patch.dict(os.environ, {"OPENROUTER_API_KEY":"fixture-secret"}), patch.object(remote.http.client,"HTTPSConnection") as conn, patch.object(remote,"utcnow",return_value=start):
            for request, kw in [(req,dict(params,corpus_id=remote.corpus.CORPUS_ID)),
                                (frozen_request(),params), (req,dict(params,ack_public_cloud=False)),
                                (req,dict(params,language="ja")), (req,dict(params,corpus_id="arbitrary")),
                                (dict(req,surface=req["surface"]+" "),params),
                                (req,dict(params,quota_requested_at=None,arm_started_at=None))]:
                with self.assertRaises(ValueError):
                    remote.decode(fixture_config(),request,**kw)
                conn.assert_not_called()
            conn.return_value.getresponse.return_value = http_response(fixture_envelope())
            raw, info = remote.decode(fixture_config(),req,**params)
            self.assertEqual(b"bad JSON",raw)
            payload = json.loads(conn.return_value.request.call_args.kwargs["body"])
            self.assertEqual(req,json.loads(payload["messages"][1]["content"]))
            self.assertEqual({"prompt":0,"completion":0,"request":0},payload["provider"]["max_price"])
            self.assertFalse(payload["provider"]["allow_fallbacks"])
            self.assertEqual(0,info["usage"]["cost"])
        with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote,"utcnow",return_value=start+timedelta(seconds=61)),patch.object(remote.http.client,"HTTPSConnection") as conn:
            with self.assertRaises(local.AdapterFailure) as err:
                remote.decode(fixture_config(),req,**params)
            self.assertEqual("QUOTA-WINDOW",err.exception.code)
            conn.assert_not_called()

    def test_288_staged_and_quota(self):
        start = datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        identity = trial.execution_identity()
        with tempfile.TemporaryDirectory() as d, patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files = self.prepare(Path(d))
            study = json.loads(files[remote.MANIFEST])
            self.assertEqual(remote.COMP_PROTOCOL,study["protocol_id"])
            self.assertEqual(96,study["policy"]["max_requests_per_arm"])
            self.assertEqual(288,study["policy"]["max_requests_per_study"])
            self.assertEqual(288*128,study["max_requested_completion_tokens"])
            calls,fake = fixtures.OpenRouterStudyTests().fake_subprocess(files)
            def child(argv,**kw):
                self.assertIn("--corpus-id",argv)
                self.assertEqual(comp.CORPUS_ID,argv[argv.index("--corpus-id")+1])
                return fake(argv,**kw)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=child),patch.object(trial.time,"sleep"):
                with patch.object(remote,"utcnow",return_value=start),patch.object(remote,"fetch_free_quota",return_value={"used":713,"limit":1000,"remaining":287}):
                    with self.assertRaises(ValueError):
                        remote.run_arm(bundle,pin,ack_public_cloud=True)
                    self.assertEqual([],calls)
                    self.assertFalse((remote.result_dir(bundle)/"mini-started.json").exists())
                for i,lang in enumerate(("mini","ja","en")):
                    remaining=288-96*i
                    at=start+timedelta(minutes=10*i)
                    with patch.object(remote,"utcnow",return_value=at),patch.object(remote,"fetch_free_quota",return_value={"used":1000-remaining,"limit":1000,"remaining":remaining}):
                        report=remote.run_arm(bundle,pin,ack_public_cloud=True)
                        self.assertEqual(96,len(report["rows"]))
                        self.assertEqual(1,report["exact_recovery_rate"])
                self.assertEqual(288,len(calls))
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
            summary=remote.summarize(bundle,pin)
            self.assertEqual("COMPUTED",summary["status"])
            self.assertEqual({"ja":96,"en":96,"mini":96},summary["attempted_items"])
            self.assertTrue(all(x["n"]==96 and x["counts"]["both_match"]==96 for x in summary["paired_comparisons"]))

    def test_failure_no_retry_or_comparison_and_manifest_reject(self):
        start = datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        with self.assertRaises(ValueError):
            remote.prepare_files(local.json_bytes(fixture_config()),b"fixture",study_id="x",
                preregistration_id="x",timeout_seconds=10,order=["ja","en","mini"],corpus_id=comp.CORPUS_ID)
        identity=trial.execution_identity()
        with tempfile.TemporaryDirectory() as d, patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d))
            calls,fake=fixtures.OpenRouterStudyTests().fake_subprocess(files,fail_at=2)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"utcnow",return_value=start),patch.object(remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}):
                r=remote.run_arm(bundle,pin,ack_public_cloud=True)
                self.assertEqual("NOT-ASSESSABLE",r["status"])
                self.assertEqual(2,len(calls))
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
                self.assertEqual(2,len(calls))
            self.assertIsNone(remote.summarize(bundle,pin)["paired_comparisons"])
            path=bundle/"mini-surfaces.json"
            path.write_bytes(files[path.name]+b" ")
            with self.assertRaises(ValueError):
                remote.verify_bundle(bundle,pin)
