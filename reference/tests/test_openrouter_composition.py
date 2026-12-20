"""PAIR-COMP cloud contract tests. All transport and model output are synthetic."""
import contextlib
import io
import json
import subprocess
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


CLOCK_HOOK = """
import os
if os.environ.get("SFM_TEST_FIXED_UTC_ISO"):
    import datetime as _dt_mod
    _fixed = _dt_mod.datetime.fromisoformat(os.environ["SFM_TEST_FIXED_UTC_ISO"])
    class _FixedDatetime(_dt_mod.datetime):
        @classmethod
        def now(cls, tz=None):
            return _fixed.astimezone(tz) if tz is not None else _fixed.replace(tzinfo=None)
    _dt_mod.datetime = _FixedDatetime
"""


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
            # Each arm has a predeclared set of failures. The first in each
            # set is invalid JSON; the remainder are valid but wrong CMRs.
            misses = {"mini": {1,6,7,8}, "ja": {0,1,2,3,4}, "en": {0,5,6}}
            def child(argv,**kw):
                self.assertIn("--corpus-id",argv)
                self.assertEqual(comp.CORPUS_ID,argv[argv.index("--corpus-id")+1])
                result = fake(argv,**kw)
                lang = argv[argv.index("--language")+1]
                index = (len(calls)-1) % 96
                if index not in misses[lang]:
                    return result
                if index == min(misses[lang]):
                    raw = b"bad JSON"
                else:
                    decoded = json.loads(result.stdout)
                    p = decoded["cmr"]["propositions"][0]
                    p["negated"] = not p["negated"]
                    raw = local.json_bytes(decoded)
                return subprocess.CompletedProcess(argv,0,raw,result.stderr)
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
                        # Every arm must refuse a manual attestation and one
                        # request less than the entire remaining study needs.
                        before = len(calls)
                        with self.assertRaises(ValueError):
                            remote.run_arm(bundle,pin,remaining,ack_public_cloud=True)
                        with patch.object(remote,"fetch_free_quota",return_value={"used":1001-remaining,"limit":1000,"remaining":remaining-1}):
                            with self.assertRaises(ValueError):
                                remote.run_arm(bundle,pin,ack_public_cloud=True)
                        self.assertEqual(before,len(calls))
                        self.assertFalse((remote.result_dir(bundle)/f"{lang}-started.json").exists())
                        report=remote.run_arm(bundle,pin,ack_public_cloud=True)
                        self.assertEqual(96,len(report["rows"]))
                        self.assertEqual((96-len(misses[lang]))/96,report["exact_recovery_rate"])
                        self.assertEqual(1,report["counts"]["INVALID-RESPONSE"])
                        self.assertEqual(len(misses[lang])-1,report["counts"]["NONMATCH"])
                        self.assertEqual(96-len(misses[lang]),report["counts"]["EXACT-MATCH"])
                self.assertEqual(288,len(calls))
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
            summary=remote.summarize(bundle,pin)
            self.assertEqual("COMPUTED",summary["status"])
            self.assertEqual({"ja":96,"en":96,"mini":96},summary["attempted_items"])
            self.assertEqual({"ja":91/96,"en":93/96,"mini":92/96},summary["arm_rates"])
            expected = {("ja","en"):(89,2,4,1,-2/96),
                        ("ja","mini"):(88,3,4,1,-1/96),
                        ("en","mini"):(90,3,2,1,1/96)}
            self.assertEqual(3,len(summary["paired_comparisons"]))
            for pair in summary["paired_comparisons"]:
                a,b = pair["a"],pair["b"]
                both,ao,bo,neither,delta = expected[(a,b)]
                self.assertEqual(96,pair["n"])
                self.assertEqual(dict(both_match=both,a_only=ao,b_only=bo,neither_match=neither),pair["counts"])
                self.assertEqual(delta,pair["exact_recovery_difference_a_minus_b"])
                self.assertEqual([{"item_id":f"pair-comp-{i:03d}","a_match":i not in misses[a],
                                   "b_match":i not in misses[b]} for i in range(96)],pair["paired_rows"])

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


    def test_real_child_cli_with_pinned_composition(self):
        # Reuse the legacy test-only HTTPS startup hook; actual adapter subprocess,
        # corpus selection, send window, stdout/stderr and replay all remain real.
        for mode in ("complete","429"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                root=Path(d)
                hook=root/"hook"
                hook.mkdir()
                (hook/"sitecustomize.py").write_text(fixtures.SYNTHETIC_HTTPS_FIXTURE + CLOCK_HOOK,encoding="utf-8")
                config=root/"config.json"
                evidence=root/"model-evidence"
                config.write_bytes(local.json_bytes(fixture_config()))
                evidence.write_bytes(b"synthetic HTTPS fixture only")
                bundle=root/"study"
                log=root/"calls.jsonl"
                files=remote.frozen_files(comp.CORPUS_ID)
                golds={i["id"]:i["cmr"] for i in json.loads(files["benchmark.json"])["items"]}
                spec=files["mini-specification.txt"].decode()
                rows=sorted(json.loads(files["mini-surfaces.json"])["items"],key=lambda r:r["item_id"])
                expected=[trial.request_for(r["surface"],spec) for r in rows]
                gold_file=root/"fixture-golds.json"
                gold_file.write_bytes(local.json_bytes({r["surface"]:golds[r["item_id"]] for r in rows}))
                fixed_utc="2026-11-27T12:00:00+00:00"
                env={"OPENROUTER_API_KEY":"fixture-secret",
                     "SFM_TEST_CALLS":str(log),"SFM_TEST_MODE":mode,"SFM_TEST_GOLDS":str(gold_file),
                     "SFM_TEST_FIXED_UTC_ISO":fixed_utc,
                     "PYTHONPATH":str(hook)+os.pathsep+str(Path(__file__).resolve().parents[1])}
                prepare=["prepare","--config",str(config),"--model-evidence",str(evidence),
                         "--bundle",str(bundle),"--study-id","comp-fixture-cli","--preregistration-id","fixture",
                         "--timeout-seconds","10","--order","mini","ja","en",
                         "--corpus-id",comp.CORPUS_ID,"--schedule","same-utc-day"]
                captured=io.StringIO()
                with patch.dict(os.environ,env),contextlib.redirect_stdout(captured):
                    self.assertEqual(0,remote.main(prepare))
                pin=captured.getvalue().strip()
                common=["--bundle",str(bundle),"--study-sha256",pin]
                args=["run-arm"]+common+["--ack-public-cloud"]
                quota={"used":0,"limit":1000,"remaining":1000}
                # Only quota metadata, pacing, and the test clock are controlled so
                # UTC midnight rollover cannot flake the synthetic success path (#204).
                # Children still execute the real same-day clock guard and fake HTTPS.
                parent_now=datetime.fromisoformat(fixed_utc)
                child_out,child_err=io.StringIO(),io.StringIO()
                with patch.dict(os.environ,env),patch.object(trial.time,"sleep"),patch.object(remote,"utcnow",return_value=parent_now),patch.object(remote,"fetch_free_quota",return_value=quota),contextlib.redirect_stdout(child_out),contextlib.redirect_stderr(child_err):
                    self.assertEqual(0,remote.main(["verify"]+common))
                    self.assertFalse(log.exists())
                    rc=remote.main(args)
                    sanitized=child_err.getvalue().replace("fixture-secret","[REDACTED]")[-500:]
                    self.assertEqual(0 if mode=="complete" else 2,rc,f"mode={mode} rc={rc} stderr={sanitized!r}")
                    calls=[json.loads(x) for x in log.read_text().splitlines()]
                    n=96 if mode=="complete" else 2
                    self.assertEqual(expected[:n],calls)
                    output=remote.result_dir(bundle)
                    self.assertTrue((output/"mini-started.json").is_file())
                    report=trial.parse_json((output/"mini-report.json").read_bytes())
                    self.assertEqual(n,len(report["rows"]))
                    self.assertEqual(96,report["n_planned"])
                    self.assertEqual("EXACT-MATCH",report["rows"][0]["status"])
                    for row in report["rows"][:96 if mode=="complete" else 1]:
                        remote.validate_diagnostic(row)
                        self.assertEqual("EXACT-MATCH",row["status"])
                        self.assertEqual(0,row["adapter_diagnostic"]["usage"]["cost"])
                        self.assertEqual(12,row["adapter_diagnostic"]["usage"]["prompt_tokens"])
                        self.assertEqual("RETAINED-BYTES-VERIFIED",remote.paired.verify_observation(row,golds[row["item_id"]]))
                    if mode=="complete":
                        self.assertEqual("COMPUTED",report["status"])
                        self.assertEqual(1,report["exact_recovery_rate"])
                    else:
                        self.assertEqual("NOT-ASSESSABLE",report["status"])
                        self.assertIsNone(report["exact_recovery_rate"])
                        last=report["rows"][-1]["adapter_diagnostic"]
                        self.assertEqual("HTTP-STATUS",last["reason"])
                        self.assertEqual(429,last["http_status"])
                        self.assertIsNone(last["usage"])
                        self.assertEqual(2,remote.main(args))
                        self.assertEqual(2,len(log.read_text().splitlines()))
                    summary=root/"summary.json"
                    self.assertEqual(2,remote.main(["summarize"]+common+["--output",str(summary)]))
                    saved=trial.parse_json(summary.read_bytes())
                    self.assertEqual(remote.summarize(bundle,pin),saved)
                    self.assertEqual(["mini"],saved["started_arms"])
                    self.assertEqual(["ja","en"],saved["not_started_arms"])
                    self.assertEqual(n,saved["attempted_items"]["mini"])
                    self.assertEqual(1 if mode=="complete" else None,saved["arm_rates"]["mini"])
                    self.assertIsNone(saved["paired_comparisons"])
                    self.assertFalse((output/"ja-started.json").exists())
                    self.assertNotIn(b"fixture-secret",(output/"mini-report.json").read_bytes())


    def test_real_child_cli_rejects_utc_midnight_rollover(self):
        # Parent starts right before UTC midnight while the real child executes
        # after rollover; check_send_window must reject before sending HTTPS.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            hook=root/"hook"
            hook.mkdir()
            (hook/"sitecustomize.py").write_text(fixtures.SYNTHETIC_HTTPS_FIXTURE + CLOCK_HOOK,encoding="utf-8")
            config=root/"config.json"
            evidence=root/"model-evidence"
            config.write_bytes(local.json_bytes(fixture_config()))
            evidence.write_bytes(b"synthetic HTTPS fixture only")
            bundle=root/"study"
            log=root/"calls.jsonl"
            files=remote.frozen_files(comp.CORPUS_ID)
            golds={i["id"]:i["cmr"] for i in json.loads(files["benchmark.json"])["items"]}
            rows=sorted(json.loads(files["mini-surfaces.json"])["items"],key=lambda r:r["item_id"])
            gold_file=root/"fixture-golds.json"
            gold_file.write_bytes(local.json_bytes({r["surface"]:golds[r["item_id"]] for r in rows}))
            env={"OPENROUTER_API_KEY":"fixture-secret",
                 "SFM_TEST_CALLS":str(log),"SFM_TEST_MODE":"complete","SFM_TEST_GOLDS":str(gold_file),
                 "SFM_TEST_FIXED_UTC_ISO":"2026-11-28T00:00:00+00:00",
                 "PYTHONPATH":str(hook)+os.pathsep+str(Path(__file__).resolve().parents[1])}
            prepare=["prepare","--config",str(config),"--model-evidence",str(evidence),
                     "--bundle",str(bundle),"--study-id","comp-fixture-rollover","--preregistration-id","fixture",
                     "--timeout-seconds","10","--order","mini","ja","en",
                     "--corpus-id",comp.CORPUS_ID,"--schedule","same-utc-day"]
            captured=io.StringIO()
            with patch.dict(os.environ,env),contextlib.redirect_stdout(captured):
                self.assertEqual(0,remote.main(prepare))
            pin=captured.getvalue().strip()
            args=["run-arm","--bundle",str(bundle),"--study-sha256",pin,"--ack-public-cloud"]
            parent_now=datetime(2026,11,27,23,59,59,tzinfo=timezone.utc)
            quota={"used":0,"limit":1000,"remaining":1000}
            child_err=io.StringIO()
            with patch.dict(os.environ,env),patch.object(trial.time,"sleep"),patch.object(remote,"utcnow",return_value=parent_now),patch.object(remote,"fetch_free_quota",return_value=quota),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(child_err):
                rc=remote.main(args)
                sanitized=child_err.getvalue().replace("fixture-secret","[REDACTED]")[-500:]
                self.assertEqual(2,rc,f"expected rollover reject, stderr={sanitized!r}")
            self.assertFalse(log.exists(),"child must not issue HTTPS call after UTC midnight rollover")
            report=trial.parse_json((remote.result_dir(bundle)/"mini-report.json").read_bytes())
            self.assertEqual("NOT-ASSESSABLE",report["status"])
            self.assertEqual("QUOTA-WINDOW",report["rows"][-1]["adapter_diagnostic"]["reason"])
