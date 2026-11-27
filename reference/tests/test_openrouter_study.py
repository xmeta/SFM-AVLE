import http.client
import io
import contextlib
import sys
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from sfm_avle_ref import decoder_trial as trial
from sfm_avle_ref import local_decoder as local
from sfm_avle_ref import openrouter_study as remote


def fixture_config():
    return {"schema":"sfm-avle-openrouter-free-config/v1",
            "model_family":"fixture","model_id":"example/fixture:free","model_revision":"fixture/1",
            "provider_slug":"fixture-provider","provider_name":"Fixture Provider",
            "temperature":0,"max_tokens":128,"http_timeout_seconds":5}


def fixture_envelope():
    return {"model":"example/fixture:free","provider":"Fixture Provider",
            "choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"bad JSON"}}],
            "usage":{"prompt_tokens":12,"completion_tokens":2,"total_tokens":14,"cost":0}}


def http_response(value, status=200):
    body=local.json_bytes(value)
    data=(f"HTTP/1.1 {status} Test\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode()+body
    class Socket:
        def makefile(self,*args,**kwargs):
            return io.BytesIO(data)
    resp=http.client.HTTPResponse(Socket())
    resp.begin()
    return resp


def frozen_request(lang="mini"):
    files=remote.paired.frozen_corpus()
    return trial.request_for(json.loads(files[f"{lang}-surfaces.json"])["items"][0]["surface"],
                             files[f"{lang}-specification.txt"].decode())


SYNTHETIC_HTTPS_FIXTURE = '''
import http.client
import io
import json
import os
from pathlib import Path
class FakeHTTPS:
    def __init__(self, host, port, *, timeout, context):
        assert host == "openrouter.ai" and port == 443 and context.check_hostname
    def connect(self):
        pass
    def request(self, method, path, *, body, headers):
        assert method == "POST" and path == "/api/v1/chat/completions"
        assert headers["Authorization"] == "Bearer fixture-secret"
        p = json.loads(body)
        assert p["model"] == "example/fixture:free"
        assert p["provider"]["only"] == ["fixture-provider"]
        assert p["provider"]["allow_fallbacks"] is False
        assert p["provider"]["max_price"] == {"prompt":0,"completion":0,"request":0}
        log = Path(os.environ["SFM_TEST_CALLS"])
        with log.open("a", encoding="utf-8") as out:
            out.write(json.dumps(json.loads(p["messages"][1]["content"]))+"\\n")
        n = len(log.read_text().splitlines())
        mode = os.environ["SFM_TEST_MODE"]
        status = 429 if n == 2 and mode == "429" else 200
        cost = 0.125 if n == 2 and mode == "cost" else 0
        content = "bad JSON"
        if "SFM_TEST_GOLDS" in os.environ:
            golds = json.loads(Path(os.environ["SFM_TEST_GOLDS"]).read_text(encoding="utf-8"))
            request = json.loads(p["messages"][1]["content"])
            content = json.dumps({"status":"ok","cmr":golds[request["surface"]]})
        value = {"model":"example/fixture:free","provider":"Fixture Provider",
                 "choices":[{"finish_reason":"stop","message":{"role":"assistant","content":content}}],
                 "usage":{"prompt_tokens":12,"completion_tokens":2,"total_tokens":14,"cost":cost}}
        raw = json.dumps(value).encode()
        wire = ("HTTP/1.1 %d Test\\r\\nContent-Length: %d\\r\\nConnection: close\\r\\n\\r\\n" % (status,len(raw))).encode()+raw
        class Socket:
            def makefile(self,*args,**kwargs):
                return io.BytesIO(wire)
        self.response = http.client.HTTPResponse(Socket())
        self.response.begin()
    def getresponse(self):
        return self.response
    def close(self):
        pass
http.client.HTTPSConnection = FakeHTTPS
'''


class OpenRouterTransportTests(unittest.TestCase):
    def test_free_request_and_secret_handling(self):
        cfg=fixture_config()
        req=frozen_request()
        with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}), patch.object(remote.http.client,"HTTPSConnection") as connect:
            conn=connect.return_value
            conn.getresponse.return_value=http_response(fixture_envelope())
            raw, info=remote.decode(cfg,req,ack_public_cloud=True,language="mini")
            self.assertEqual(b"bad JSON",raw)
            self.assertEqual(0,info["usage"]["cost"])
            self.assertEqual(info,remote.parse_diagnostic(remote.PREFIX+local.json_bytes(info),"INVALID-RESPONSE"))
            self.assertEqual(("openrouter.ai",443),connect.call_args.args)
            self.assertTrue(connect.call_args.kwargs["context"].check_hostname)
            args,kwargs=conn.request.call_args
            self.assertEqual(("POST","/api/v1/chat/completions"),args)
            self.assertEqual("Bearer fixture-secret",kwargs["headers"]["Authorization"])
            payload=json.loads(kwargs["body"])
            self.assertEqual(cfg["model_id"],payload["model"])
            self.assertEqual({"prompt":0,"completion":0,"request":0},payload["provider"]["max_price"])
            self.assertEqual(["fixture-provider"],payload["provider"]["only"])
            self.assertFalse(payload["provider"]["allow_fallbacks"])
            self.assertNotIn("models",payload)
            self.assertEqual(req,json.loads(payload["messages"][1]["content"]))
            self.assertNotIn(b"fixture-secret",kwargs["body"])
            self.assertNotIn("fixture-secret",str(info))

    def test_reject_paid_router_and_missing_key(self):
        for model in ("example/fixture","openrouter/free","openrouter/auto","openrouter/fixture:free"):
            with self.subTest(model=model), self.assertRaises(ValueError):
                remote.config_from(local.json_bytes(dict(fixture_config(),model_id=model)))
        with self.assertRaises(ValueError):
            remote.config_from(local.json_bytes(dict(fixture_config(),api_key="secret")))
        with patch.dict(os.environ,{},clear=True),patch.object(remote.http.client,"HTTPSConnection") as connect:
            with self.assertRaises(local.AdapterFailure) as caught:
                remote.decode(fixture_config(),frozen_request(),ack_public_cloud=True,language="mini")
            self.assertEqual("KEY-UNAVAILABLE",caught.exception.code)
            connect.assert_not_called()

    def test_send_boundary(self):
        good=frozen_request()
        ja=frozen_request("ja")
        variants=[(good,False,"mini"),(good,True,"ja"),
                  (dict(good,language_specification="arbitrary"),True,"mini"),
                  (dict(good,surface=ja["surface"]),True,"mini"),
                  (dict(good,surface=good["surface"]+" "),True,"mini"),
                  (dict(good,task="other"),True,"mini")]
        with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote.http.client,"HTTPSConnection") as connect:
            for req,consent,lang in variants:
                with self.subTest(consent=consent,lang=lang),self.assertRaises(ValueError):
                    remote.decode(fixture_config(),req,ack_public_cloud=consent,language=lang)
                connect.assert_not_called()

    def test_fail_closed_on_price_identity_and_http(self):
        req=frozen_request()
        for change,code in (({"model":"example/other:free"},"MODEL-ECHO"),
                            ({"provider":"other"},"PROVIDER-ECHO"),
                            ({"usage":{"cost":0.001}},"COST-OR-USAGE"),
                            ({"usage":None},"COST-OR-USAGE"),
                            ({"error":{"message":"secret body"}},"API-ERROR"),
                            ({"choices":None},"API-CHOICES")):
            with self.subTest(code=code),patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote.http.client,"HTTPSConnection") as connect:
                connect.return_value.getresponse.return_value=http_response(dict(fixture_envelope(),**change))
                with self.assertRaises(local.AdapterFailure) as caught:
                    remote.decode(fixture_config(),req,ack_public_cloud=True,language="mini")
                self.assertEqual(code,caught.exception.code)
                connect.return_value.request.assert_called_once()
        for status in (302,402,429,503):
            with self.subTest(status=status),patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote.http.client,"HTTPSConnection") as connect:
                connect.return_value.getresponse.return_value=http_response({},status)
                with self.assertRaises(local.AdapterFailure) as caught:
                    remote.decode(fixture_config(),req,ack_public_cloud=True,language="mini")
                self.assertEqual("HTTP-STATUS",caught.exception.code)
                self.assertEqual(status,caught.exception.http_status)
                connect.return_value.request.assert_called_once()


class OpenRouterStudyTests(unittest.TestCase):
    def prepare(self, root, schedule="daily-spaced"):
        files=remote.prepare_files(local.json_bytes(fixture_config()),b"synthetic fixture evidence",
            study_id="fixture",preregistration_id="fixture-registration",timeout_seconds=10,
            order=["ja","en","mini"],schedule=schedule)
        bundle=root/"study"
        remote.paired.write_bundle(bundle,files)
        return bundle,trial.digest(files[remote.MANIFEST]),files

    def fake_subprocess(self, files, fail_at=None):
        golds={i["id"]:i["cmr"] for i in json.loads(files["benchmark.json"])["items"]}
        expected={}
        for lang in remote.paired.ARMS:
            spec=files[f"{lang}-specification.txt"].decode()
            for row in json.loads(files[f"{lang}-surfaces.json"])["items"]:
                expected[(spec,row["surface"])]=golds[row["item_id"]]
        calls=[]
        def fake(argv,*,input,**kwargs):
            req=json.loads(input)
            calls.append(req)
            if len(calls)==fail_at:
                info={"reason":"HTTP-STATUS","finish_reason":None,"http_status":429,"usage":None}
                return subprocess.CompletedProcess(argv,2,b"",remote.PREFIX+local.json_bytes(info))
            cmr=expected[(req["language_specification"],req["surface"])]
            info={"reason":"CONTENT","finish_reason":"stop","http_status":200,
                  "usage":{"prompt_tokens":12,"completion_tokens":2,"total_tokens":14,"cost":0}}
            return subprocess.CompletedProcess(argv,0,local.json_bytes({"status":"ok","cmr":cmr}),
                                               remote.PREFIX+local.json_bytes(info))
        return calls,fake

    def test_staged_complete_and_quota_preflight(self):
        identity=trial.execution_identity()
        start=datetime(2026,11,27,0,0,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d))
            calls,fake=self.fake_subprocess(files)
            self.assertNotIn(b"fixture-secret",files[remote.MANIFEST])
            self.assertEqual("NOT-ASSESSABLE",remote.summarize(bundle,pin)["status"])
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep") as sleep:
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,47,ack_public_cloud=True)
                self.assertEqual([],calls)
                with patch.object(remote,"utcnow",return_value=start):
                    report=remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                    self.assertEqual(48,len(report["rows"]))
                    self.assertEqual(1,report["exact_recovery_rate"])
                    self.assertEqual(47,sleep.call_count)
                    sleep.assert_called_with(3.2)
                    with self.assertRaises(ValueError):
                        remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(48,len(calls))
                with patch.object(remote,"utcnow",return_value=start+timedelta(hours=24)):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                with patch.object(remote,"utcnow",return_value=start+timedelta(hours=48)):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(144,len(calls))
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
            expected=[]
            for lang in ("ja","en","mini"):
                spec=files[f"{lang}-specification.txt"].decode()
                rows=json.loads(files[f"{lang}-surfaces.json"])["items"]
                expected.extend(trial.request_for(row["surface"],spec) for row in sorted(rows,key=lambda r:r["item_id"]))
            self.assertEqual(expected,calls)
            summary=remote.summarize(bundle,pin)
            self.assertEqual("COMPUTED",summary["status"])
            self.assertEqual({"ja":1,"en":1,"mini":1},summary["arm_rates"])
            self.assertEqual(3,len(summary["paired_comparisons"]))
            self.assertTrue(all(p["counts"]["both_match"]==48 for p in summary["paired_comparisons"]))
            self.assertEqual(144,sum(summary["attempted_items"].values()))
            for lang,sha in summary["arm_report_sha256"].items():
                raw=(remote.result_dir(bundle)/f"{lang}-report.json").read_bytes()
                self.assertEqual(sha,trial.digest(raw))
                self.assertNotIn(b"fixture-secret",raw)

    def test_429_stops_immediately_without_retry_or_imputation(self):
        identity=trial.execution_identity()
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d))
            calls,fake=self.fake_subprocess(files,fail_at=3)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"):
                report=remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(3,len(calls))
                self.assertEqual(3,len(report["rows"]))
                self.assertEqual("NOT-ASSESSABLE",report["status"])
                self.assertIsNone(report["exact_recovery_rate"])
                self.assertEqual(429,report["rows"][-1]["adapter_diagnostic"]["http_status"])
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(3,len(calls))
            summary=remote.summarize(bundle,pin)
            self.assertIsNone(summary["paired_comparisons"])
            self.assertEqual(["ja"],summary["started_arms"])
            self.assertEqual(["en","mini"],summary["not_started_arms"])

    def test_tamper_or_missing_key_before_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            bundle,pin,files=self.prepare(Path(d))
            with patch.dict(os.environ,{},clear=True),patch.object(trial,"run") as launch:
                with self.assertRaises(local.AdapterFailure):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertFalse(remote.result_dir(bundle).exists())
                launch.assert_not_called()
            path=bundle/"en-plan.json"
            path.write_bytes(files["en-plan.json"]+b" ")
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial,"run") as launch:
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                launch.assert_not_called()

    def test_diagnostic_tampering_and_missing_diagnostic_stop(self):
        identity=trial.execution_identity()
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d))
            calls,fake=self.fake_subprocess(files)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"):
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48)
                self.assertEqual([],calls)
                report=remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                row=report["rows"][0]
                import copy
                changed=copy.deepcopy(row)
                changed["adapter_diagnostic"]["usage"]["prompt_tokens"]=999
                with self.assertRaises(ValueError):
                    remote.validate_diagnostic(changed)
                changed=copy.deepcopy(row)
                changed["adapter_diagnostic"].update(reason="HTTP-STATUS",http_status=429)
                raw=remote.PREFIX+local.json_bytes(changed["adapter_diagnostic"])
                changed.update(stderr_bytes=len(raw),stderr_sha256=trial.digest(raw))
                with self.assertRaises(ValueError):
                    remote.validate_diagnostic(changed)
                report["rows"][0]["adapter_diagnostic"]["usage"]["prompt_tokens"]=999
                (remote.result_dir(bundle)/"ja-report.json").write_bytes(local.json_bytes(report))
                with self.assertRaises(ValueError):
                    remote.summarize(bundle,pin)
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(48,len(calls))
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d))
            calls,fake=self.fake_subprocess(files)
            def missing(*args,**kwargs):
                p=fake(*args,**kwargs)
                return subprocess.CompletedProcess(p.args,0,p.stdout,b"")
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=missing),patch.object(trial.time,"sleep"):
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(1,len(calls))
                report=json.loads((remote.result_dir(bundle)/"ja-unverified-report.json").read_bytes())
                self.assertEqual("NOT-ASSESSABLE",report["status"])
                self.assertTrue(report["rows"][0]["diagnostic_contract_failure"])
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
                self.assertEqual(1,len(calls))
            self.assertIsNone(remote.summarize(bundle,pin)["paired_comparisons"])

    def test_post_run_bundle_change_preserves_unverified_report(self):
        identity=trial.execution_identity()
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d))
            calls,fake=self.fake_subprocess(files)
            def mutate(*args,**kwargs):
                result=fake(*args,**kwargs)
                if len(calls)==48:
                    (bundle/"en-plan.json").write_bytes(b"changed")
                return result
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=mutate),patch.object(trial.time,"sleep"):
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,48,ack_public_cloud=True)
            path=remote.result_dir(bundle)/"ja-unverified-report.json"
            self.assertEqual(48,len(json.loads(path.read_bytes())["rows"]))
            self.assertFalse((remote.result_dir(bundle)/"ja-report.json").exists())


    def test_real_child_cli_with_synthetic_https_only(self):
        # The child runs the actual adapter CLI. Only the HTTPS transport is
        # substituted at Python startup, in a temporary test-only import path.
        # No network, actual key, production endpoint override or model calls.
        fixture = SYNTHETIC_HTTPS_FIXTURE
        for mode in ("complete","429","cost"):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                root=Path(d)
                hook=root/"hook"
                hook.mkdir()
                (hook/"sitecustomize.py").write_text(fixture,encoding="utf-8")
                config=root/"config.json"
                evidence=root/"model-evidence"
                config.write_bytes(local.json_bytes(fixture_config()))
                evidence.write_bytes(b"synthetic HTTPS fixture only")
                bundle=root/"study"
                log=root/"calls.jsonl"
                env={"OPENROUTER_API_KEY":"fixture-secret",
                     "SFM_TEST_CALLS":str(log),"SFM_TEST_MODE":mode,
                     "PYTHONPATH":str(hook)+os.pathsep+str(Path(__file__).resolve().parents[1])}
                prepare=["prepare","--config",str(config),"--model-evidence",str(evidence),
                    "--bundle",str(bundle),"--study-id","fixture-cli","--preregistration-id","fixture",
                    "--timeout-seconds","10","--order","ja","en","mini"]
                captured=io.StringIO()
                with patch.dict(os.environ,env),contextlib.redirect_stdout(captured):
                    self.assertEqual(0,remote.main(prepare))
                pin=captured.getvalue().strip()
                common=["--bundle",str(bundle),"--study-sha256",pin]
                args=["run-arm"]+common+["--remaining-requests","48","--ack-public-cloud"]
                # Suppress only pacing in parent; real subprocess and child CLI remain intact.
                with patch.dict(os.environ,env),patch.object(trial.time,"sleep"),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(0,remote.main(["verify"]+common))
                    self.assertFalse(log.exists())
                    self.assertEqual(0 if mode=="complete" else 2,remote.main(args))
                    calls=[json.loads(x) for x in log.read_text().splitlines()]
                    files=remote.paired.frozen_corpus()
                    spec=files["ja-specification.txt"].decode()
                    rows=json.loads(files["ja-surfaces.json"])["items"]
                    expected=[trial.request_for(r["surface"],spec) for r in sorted(rows,key=lambda r:r["item_id"])]
                    self.assertEqual(expected[:48 if mode=="complete" else 2],calls)
                    output=remote.result_dir(bundle)
                    self.assertTrue((output/"ja-started.json").exists())
                    report=json.loads((output/"ja-report.json").read_bytes())
                    self.assertEqual("INVALID-RESPONSE",report["rows"][0]["status"])
                    self.assertEqual(0,report["rows"][0]["adapter_diagnostic"]["usage"]["cost"])
                    self.assertEqual(12,report["rows"][0]["adapter_diagnostic"]["usage"]["prompt_tokens"])
                    remote.validate_diagnostic(report["rows"][0])
                    if mode=="complete":
                        self.assertEqual(0,report["exact_recovery_rate"])
                        self.assertEqual(48,len(report["rows"]))
                    else:
                        self.assertIsNone(report["exact_recovery_rate"])
                        self.assertEqual(2,len(report["rows"]))
                        last=report["rows"][-1]["adapter_diagnostic"]
                        self.assertEqual("HTTP-STATUS" if mode=="429" else "COST-OR-USAGE",last["reason"])
                        if mode=="429":
                            self.assertEqual(429,last["http_status"])
                        else:
                            self.assertEqual(.125,last["reported_cost"])
                        self.assertEqual(2,remote.main(args))
                        self.assertEqual(2,len(log.read_text().splitlines()))
                    summary=root/"summary.json"
                    self.assertEqual(2,remote.main(["summarize"]+common+["--output",str(summary)]))
                    self.assertIsNone(json.loads(summary.read_bytes())["paired_comparisons"])
                    self.assertFalse((output/"en-started.json").exists())
                    self.assertNotIn(b"fixture-secret",(output/"ja-report.json").read_bytes())


    def test_same_day_verified_quota_and_complete_comparison(self):
        identity=trial.execution_identity()
        start=datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d),"same-utc-day")
            study=json.loads(files[remote.MANIFEST])
            self.assertEqual("same-utc-day",study["schedule"])
            self.assertEqual("API-REPORTED-AT-LEAST-ALL-UNSTARTED-ARM-REQUESTS",study["policy"]["remaining_daily_quota"])
            calls,fake=self.fake_subprocess(files)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"utcnow",return_value=start),patch.object(remote,"fetch_free_quota",return_value={"used":857,"limit":1000,"remaining":143}) as quota:
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,1000,ack_public_cloud=True)
                quota.assert_not_called()
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
                self.assertEqual([],calls)
                self.assertFalse((remote.result_dir(bundle)/"ja-started.json").exists())
            for i,lang in enumerate(("ja","en","mini")):
                q={"used":i*48,"limit":1000,"remaining":1000-i*48}
                at=start+timedelta(minutes=i*10)
                with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"utcnow",return_value=at),patch.object(remote,"fetch_free_quota",return_value=q) as quota:
                    report=remote.run_arm(bundle,pin,ack_public_cloud=True)
                    quota.assert_called_once_with(5)
                    self.assertEqual(48,len(report["rows"]))
                marker=json.loads((remote.result_dir(bundle)/f"{lang}-started.json").read_bytes())
                self.assertEqual(q,marker["api_reported_free_quota"])
                self.assertEqual(at.isoformat(),marker["quota_observed_at"])
                self.assertEqual(at.isoformat(),marker["quota_requested_at"])
                self.assertNotIn("remaining_daily_quota_attested",marker)
            self.assertEqual(144,len(calls))
            summary=remote.summarize(bundle,pin)
            self.assertEqual("COMPUTED",summary["status"])
            self.assertEqual(3,len(summary["paired_comparisons"]))

    def test_same_day_rejects_next_date_and_low_remaining_quota(self):
        identity=trial.execution_identity()
        start=datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d),"same-utc-day")
            calls,fake=self.fake_subprocess(files)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}),patch.object(remote,"utcnow",return_value=start):
                remote.run_arm(bundle,pin,ack_public_cloud=True)
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"fetch_free_quota",return_value={"used":905,"limit":1000,"remaining":95}),patch.object(remote,"utcnow",return_value=start+timedelta(minutes=10)):
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"fetch_free_quota") as quota,patch.object(remote,"utcnow",return_value=start+timedelta(days=1)):
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
                quota.assert_not_called()
            self.assertEqual(48,len(calls))
            self.assertFalse((remote.result_dir(bundle)/"en-started.json").exists())
            self.assertIsNone(remote.summarize(bundle,pin)["paired_comparisons"])

    def test_live_quota_metadata_only_and_fail_closed(self):
        with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote.http.client,"HTTPSConnection") as connect:
            conn=connect.return_value
            conn.getresponse.return_value=http_response({"data":{"free_model_daily_requests":{"used":0,"limit":1000,"remaining":1000},"label":"do-not-retain"}})
            self.assertEqual({"used":0,"limit":1000,"remaining":1000},remote.fetch_free_quota(5))
            self.assertEqual(("openrouter.ai",443),connect.call_args.args)
            self.assertTrue(connect.call_args.kwargs["context"].check_hostname)
            self.assertEqual(("GET","/api/v1/key"),conn.request.call_args.args)
            self.assertEqual("Bearer fixture-secret",conn.request.call_args.kwargs["headers"]["Authorization"])
            for value in (None,{"used":0,"limit":1000,"remaining":999},{"used":False,"limit":1000,"remaining":1000}):
                conn.getresponse.return_value=http_response({"data":{"free_model_daily_requests":value}})
                with self.assertRaises(ValueError):
                    remote.fetch_free_quota(5)
            conn.getresponse.return_value=http_response({},401)
            with self.assertRaises(ValueError):
                remote.fetch_free_quota(5)

    def test_same_day_midnight_crossing_preserves_unverified(self):
        identity=trial.execution_identity()
        start=datetime(2026,11,27,23,59,tzinfo=timezone.utc)
        clock=[start]
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d),"same-utc-day")
            calls,fake=self.fake_subprocess(files)
            def cross(*args,**kwargs):
                result=fake(*args,**kwargs)
                if len(calls)==48:
                    clock[0]=start+timedelta(minutes=2)
                return result
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial.subprocess,"run",side_effect=cross),patch.object(trial.time,"sleep"),patch.object(remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}),patch.object(remote,"utcnow",side_effect=lambda:clock[0]):
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
            path=remote.result_dir(bundle)/"ja-unverified-report.json"
            self.assertEqual(48,len(json.loads(path.read_bytes())["rows"]))
            self.assertFalse((remote.result_dir(bundle)/"ja-report.json").exists())
            self.assertIsNone(remote.summarize(bundle,pin)["paired_comparisons"])


    def test_quota_query_time_counts_toward_freshness(self):
        identity=trial.execution_identity()
        start=datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        clock=[start]
        def slow_quota(_):
            clock[0]=start+timedelta(seconds=61)
            return {"used":0,"limit":1000,"remaining":1000}
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d),"same-utc-day")
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote,"utcnow",side_effect=lambda:clock[0]),patch.object(remote,"fetch_free_quota",side_effect=slow_quota),patch.object(trial,"run") as launch:
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
                launch.assert_not_called()
                self.assertFalse((remote.result_dir(bundle)/"ja-started.json").exists())

    def test_child_send_deadline_and_date(self):
        files=remote.paired.frozen_corpus()
        spec=files["ja-specification.txt"].decode()
        rows=sorted(json.loads(files["ja-surfaces.json"])["items"],key=lambda r:r["item_id"])
        first,later=[trial.request_for(r["surface"],spec) for r in rows[:2]]
        start=datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        params={"ack_public_cloud":True,"language":"ja","quota_requested_at":start.isoformat(),
                "arm_started_at":start.isoformat()}
        for now,request in ((start+timedelta(seconds=61),first),
                            (start+timedelta(days=1),first),
                            (start+timedelta(days=1),later)):
            with self.subTest(now=now,request=request),patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote,"utcnow",return_value=now),patch.object(remote.http.client,"HTTPSConnection") as conn:
                with self.assertRaises(local.AdapterFailure) as caught:
                    remote.decode(fixture_config(),request,**params)
                self.assertEqual("QUOTA-WINDOW",caught.exception.code)
                conn.assert_not_called()
        # TLS establishment can itself consume the remaining freshness window.
        with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote,"utcnow",side_effect=[start+timedelta(seconds=59),start+timedelta(seconds=61)]),patch.object(remote.http.client,"HTTPSConnection") as conn:
            with self.assertRaises(local.AdapterFailure) as caught:
                remote.decode(fixture_config(),first,**params)
            self.assertEqual("QUOTA-WINDOW",caught.exception.code)
            conn.return_value.connect.assert_called_once()
            conn.return_value.request.assert_not_called()
        # A later item within the same arm does not have a 60-second quota limit.
        with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote,"utcnow",return_value=start+timedelta(minutes=5)),patch.object(remote.http.client,"HTTPSConnection") as conn:
            conn.return_value.getresponse.return_value=http_response(fixture_envelope())
            raw,info=remote.decode(fixture_config(),later,**params)
            self.assertEqual(b"bad JSON",raw)
            conn.return_value.request.assert_called_once()

    def test_marker_delay_stops_first_child_without_completion(self):
        identity=trial.execution_identity()
        start=datetime(2026,11,27,1,0,tzinfo=timezone.utc)
        clock=[start]
        real_publish=trial.publish_report
        with tempfile.TemporaryDirectory() as d,patch.object(trial,"execution_identity",return_value=identity):
            bundle,pin,files=self.prepare(Path(d),"same-utc-day")
            def delayed_publish(path,report):
                real_publish(path,report)
                if path.name.endswith("-started.json"):
                    clock[0]=start+timedelta(seconds=61)
            def child(argv,*,input,**kwargs):
                # Execute the actual child CLI entrypoint, without a network.
                # Bridge binary stdin/stdout/stderr and propagate its exit code.
                import sys
                from types import SimpleNamespace
                inp,out,err=io.BytesIO(input),io.BytesIO(),io.BytesIO()
                with patch.object(sys,"stdin",SimpleNamespace(buffer=inp)),patch.object(sys,"stdout",SimpleNamespace(buffer=out)),patch.object(sys,"stderr",SimpleNamespace(buffer=err)):
                    rc=remote.main(argv[3:])
                return subprocess.CompletedProcess(argv,rc,out.getvalue(),err.getvalue())
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(remote,"utcnow",side_effect=lambda:clock[0]),patch.object(remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}),patch.object(trial,"publish_report",side_effect=delayed_publish),patch.object(trial.subprocess,"run",side_effect=child) as launch,patch.object(remote.http.client,"HTTPSConnection") as conn:
                report=remote.run_arm(bundle,pin,ack_public_cloud=True)
                self.assertEqual("NOT-ASSESSABLE",report["status"])
                self.assertEqual(1,len(report["rows"]))
                self.assertEqual("QUOTA-WINDOW",report["rows"][0]["adapter_diagnostic"]["reason"])
                conn.assert_not_called()
                self.assertEqual(1,launch.call_count)
                self.assertTrue((remote.result_dir(bundle)/"ja-started.json").exists())
                self.assertTrue((remote.result_dir(bundle)/"ja-report.json").exists())
                with self.assertRaises(ValueError):
                    remote.run_arm(bundle,pin,ack_public_cloud=True)
                self.assertEqual(1,launch.call_count)
            self.assertIsNone(remote.summarize(bundle,pin)["paired_comparisons"])
