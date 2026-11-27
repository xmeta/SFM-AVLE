import json
import io
import http.client
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch,MagicMock

from sfm_avle_ref import choice_pilot as p, paired_choice as c, local_decoder as local, decoder_trial as trial


class Clock:
    def __init__(self):
        self.t=datetime(2026,11,27,12,tzinfo=timezone.utc)
    def now(self):
        return self.t
    def sleep(self,n):
        self.t+=timedelta(seconds=n)


class ChoicePilotTests(TestCase):
    def fixture(self,root):
        plan=root/"plan.json"
        trial.publish_report(plan,p.prepare("fixture","fixture-only"))
        return plan,trial.digest(plan.read_bytes())

    def test_complete_and_stop(self):
        for fail in (False,True):
            with self.subTest(fail=fail),TemporaryDirectory() as tmp:
                root=Path(tmp)
                plan,pin=self.fixture(root)
                cases=p.frozen()
                clock=Clock()
                calls=[]
                def exchange(wire,key,check):
                    check()
                    i=len(calls)
                    case,gold,expected=cases[i]
                    self.assertEqual(expected,wire)
                    calls.append(wire)
                    clock.sleep(.25)
                    if fail and i==4:
                        return 429,b'{"error":"rate limit"}'
                    fields=c.gold_fields(gold)
                    answers={}
                    for q,m in case["option_mapping"].items():
                        v=next(k for k,value in m.items() if value==fields[q])
                        answers[q]={"type":"choice","choice":v,"probabilities":{k:float(k==v) for k in m}}
                    if not fail and i in (0,1):
                        a=answers["p1_modality"]
                        if i==0:
                            a["choice"]=next(k for k in a["probabilities"] if k!=a["choice"])
                            a["probabilities"]={k:float(k==a["choice"]) for k in a["probabilities"]}
                        else:
                            a["probabilities"]={k:.5 for k in a["probabilities"]}
                    return 200,local.json_bytes({"model":c.MODEL_ECHO,"provider":c.PROVIDER,
                        "answers":answers,"usage":{"input_tokens":100,"output_tokens":8,"cost":0,"is_byok":False}})
                out=root/"results"
                with patch.object(p,"now",clock.now),patch.object(p.time,"sleep",clock.sleep), \
                     patch.object(p.remote,"api_key",return_value="test-secret-not-on-wire-body"), \
                     patch.object(p.remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}), \
                     patch.object(p,"exchange",side_effect=exchange):
                    summary=p.run(plan,pin,out,ack_public_cloud=True)
                    self.assertEqual(5 if fail else 36,len(calls))
                    with self.assertRaises(ValueError):
                        p.run(plan,pin,out,ack_public_cloud=True)
                replay=p.audit(plan,pin,out)
                self.assertTrue(replay["final_report_present"])
                self.assertEqual(summary,replay["summary"])
                self.assertEqual("NOT-ASSESSABLE" if fail else "COMPUTED",summary["status"])
                self.assertEqual(4 if fail else 36,summary["scored"])
                if fail:
                    self.assertIsNone(summary["paired_comparisons"])
                    self.assertEqual({"sequence":4,"reason":"HTTP-STATUS"},summary["stop"])
                else:
                    arms=summary["arms"]
                    self.assertEqual([95/96,95/96,1],[arms[l]["field_accuracy"] for l in p.LANGS])
                    self.assertEqual([0,1,0],[arms[l]["observed_tied_fields"] for l in p.LANGS])
                    self.assertEqual([2/96,.5/96,0],[arms[l]["mean_question_brier"] for l in p.LANGS])
                    self.assertEqual([{"both_match":11,"a_only":0,"b_only":0,"neither_match":1},
                        {"both_match":11,"a_only":0,"b_only":1,"neither_match":0},
                        {"both_match":11,"a_only":0,"b_only":1,"neither_match":0}],
                        [x["counts"] for x in summary["paired_comparisons"]])
                    self.assertEqual([0,-1/12,-1/12],[x["exact_difference"] for x in summary["paired_comparisons"]])
                    final=out/"summary.json"
                    final_raw=final.read_bytes()
                    changed=trial.parse_json(final_raw)
                    changed["paired_comparisons"][1]["exact_difference"]=0
                    final.write_bytes(local.json_bytes(changed))
                    with self.assertRaisesRegex(ValueError,"final summary mismatch"):
                        p.audit(plan,pin,out)
                    final.unlink()
                    last=out/p.name(35,"observation")
                    last_raw=last.read_bytes()
                    last.unlink()
                    incomplete=p.audit(plan,pin,out)
                    self.assertFalse(incomplete["final_report_present"])
                    self.assertTrue(incomplete["summary"]["pending_attempt"])
                    self.assertEqual(35,incomplete["summary"]["scored"])
                    self.assertIsNone(incomplete["summary"]["paired_comparisons"])
                    last.write_bytes(last_raw)
                    final.write_bytes(final_raw)
                r=out/p.name(0,"observation")
                original=r.read_bytes()
                altered=trial.parse_json(original)
                altered["response_sha256"]="0"*64
                r.write_bytes(local.json_bytes(altered))
                with self.assertRaisesRegex(ValueError,"response digest mismatch"):
                    p.audit(plan,pin,out)
                r.write_bytes(original)
                (out/"extra.json").write_bytes(b"{}")
                with self.assertRaisesRegex(ValueError,"unexpected or out-of-order"):
                    p.audit(plan,pin,out)

    def test_plan_tamper_consent_quota(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            plan,pin=self.fixture(root)
            with patch.object(p.remote,"api_key",return_value="fixture"),patch.object(p,"exchange") as send:
                with self.assertRaises(ValueError):
                    p.run(plan,pin,root/"no-consent")
                with self.assertRaises(ValueError):
                    p.run(plan,"0"*64,root/"bad-pin",ack_public_cloud=True)
                raw=plan.read_bytes()
                altered=trial.parse_json(raw)
                altered["execution_order"][0]["request_sha256"]="0"*64
                plan.write_bytes(local.json_bytes(altered))
                with self.assertRaisesRegex(ValueError,"plan reconstruction mismatch"):
                    p.run(plan,trial.digest(plan.read_bytes()),root/"bad-plan",ack_public_cloud=True)
                plan.write_bytes(raw)
                with patch.object(p.remote,"fetch_free_quota",return_value={"used":965,"limit":1000,"remaining":35}):
                    with self.assertRaises(ValueError):
                        p.run(plan,pin,root/"low-quota",ack_public_cloud=True)
                send.assert_not_called()

    def test_transport_fixed_endpoint_and_send_guard(self):
        conn=MagicMock()
        conn.getresponse.return_value.status=200
        with patch.object(p.http.client,"HTTPSConnection",return_value=conn) as ctor, \
             patch.object(p.local,"read_body",return_value=b"{}"):
            calls=[]
            def guard():
                self.assertTrue(conn.connect.called)
                self.assertFalse(conn.request.called)
                calls.append(1)
            self.assertEqual((200,b"{}"),p.exchange(b"fixture","key",guard))
            self.assertEqual([1],calls)
            self.assertEqual(("openrouter.ai",443),ctor.call_args.args)
            self.assertEqual(("POST","/api/alpha/decisions"),conn.request.call_args.args)
            self.assertEqual(b"fixture",conn.request.call_args.kwargs["body"])
        conn=MagicMock()
        with patch.object(p.http.client,"HTTPSConnection",return_value=conn):
            with self.assertRaises(p.WindowError):
                p.exchange(b"fixture","key",lambda: (_ for _ in ()).throw(p.WindowError()))
            conn.request.assert_not_called()

    def test_quota_exception_cli_redacted_and_no_retry(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            plan,pin=self.fixture(root)
            out=root/"results"
            conn=MagicMock()
            sentinel="fixture-sensitive-response"
            conn.getresponse.side_effect=http.client.BadStatusLine(sentinel)
            args=["run","--plan",str(plan),"--pin",pin,"--output",str(out),"--ack-public-cloud"]
            stdout,stderr=io.StringIO(),io.StringIO()
            with patch.object(p.remote,"api_key",return_value="fixture-key"), \
                 patch.object(p.http.client,"HTTPSConnection",return_value=conn) as ctor, \
                 redirect_stdout(stdout),redirect_stderr(stderr):
                self.assertEqual(2,p.main(args))
                self.assertTrue(out.is_dir())
                self.assertEqual([],list(out.iterdir()))
                self.assertEqual(2,p.main(args))
                self.assertEqual(1,ctor.call_count)
                self.assertEqual(1,conn.request.call_count)
                self.assertEqual(("GET","/api/v1/key"),conn.request.call_args.args)
            self.assertNotIn(sentinel,stdout.getvalue()+stderr.getvalue())
            self.assertIn("CHOICE PILOT FAILED",stdout.getvalue())
            with self.assertRaisesRegex(ValueError,"missing run start"):
                p.audit(plan,pin,out)

    def test_run_real_exchange_failure_boundaries(self):
        key="fixture-sensitive-key"
        modes=("stale-tls","midnight-tls","transport","framing","bad-contract","secret","secret-hex")
        for mode in modes:
            with self.subTest(mode=mode),TemporaryDirectory() as tmp:
                root=Path(tmp)
                plan,pin=self.fixture(root)
                cases=p.frozen()
                clock=Clock()
                if mode=="midnight-tls":
                    clock.t=datetime(2026,11,27,23,59,40,tzinfo=timezone.utc)
                out=root/"results"
                calls=[]
                def http_response(body,*,truncated=False):
                    sock=MagicMock()
                    sock.makefile.return_value=io.BytesIO(b"HTTP/1.1 200 OK\r\nContent-Length: "+
                        str(len(body)+int(truncated)).encode()+b"\r\n\r\n"+body)
                    response=http.client.HTTPResponse(sock)
                    response.begin()
                    return response
                quota_conn=MagicMock()
                quota_conn.getresponse.return_value=http_response(local.json_bytes({
                    "data":{"free_model_daily_requests":{"used":0,"limit":1000,"remaining":1000}}}))
                conns=[quota_conn]
                def make_connection(*args,**kwargs):
                    if len(conns)==1 and not calls and not quota_conn.request.called:
                        return quota_conn
                    index=len(conns)-1
                    conn=MagicMock()
                    conns.append(conn)
                    case,gold,wire=cases[index]
                    fields=c.gold_fields(gold)
                    answers={}
                    for q,m in case["option_mapping"].items():
                        v=next(k for k,val in m.items() if val==fields[q])
                        answers[q]={"type":"choice","choice":v,"probabilities":{k:float(k==v) for k in m}}
                    body=local.json_bytes({"model":c.MODEL_ECHO,"provider":c.PROVIDER,
                        "answers":answers,"usage":{"input_tokens":100,"output_tokens":8,"cost":0,"is_byok":False}})
                    fail_here=(mode!="midnight-tls" and index==0) or (mode=="midnight-tls" and index==1)
                    def connect():
                        if fail_here and mode in ("stale-tls","midnight-tls"):
                            clock.sleep(61 if mode=="stale-tls" else 20)
                    def request(method,path,**kwargs):
                        self.assertEqual(("POST",p.ENDPOINT),(method,path))
                        self.assertEqual(wire,kwargs["body"])
                        calls.append(index)
                        if fail_here and mode=="transport":
                            raise http.client.BadStatusLine("fixture-sensitive-response")
                    conn.connect.side_effect=connect
                    conn.request.side_effect=request
                    if fail_here and mode=="bad-contract":
                        body=b'{"answers":{}}'
                    elif fail_here and mode in ("secret","secret-hex"):
                        body=key.encode() if mode=="secret" else key.encode().hex().encode()
                    conn.getresponse.return_value=http_response(body,truncated=fail_here and mode=="framing")
                    return conn
                with patch.object(p,"now",clock.now),patch.object(p.time,"sleep",clock.sleep), \
                     patch.object(p.remote,"api_key",return_value=key), \
                     patch.object(p.http.client,"HTTPSConnection",side_effect=make_connection):
                    summary=p.run(plan,pin,out,ack_public_cloud=True)
                reason={"stale-tls":"SEND-WINDOW","midnight-tls":"SEND-WINDOW",
                    "transport":"TRANSPORT-OR-FRAMING","framing":"TRANSPORT-OR-FRAMING",
                    "bad-contract":"RESPONSE-CONTRACT","secret":"SECRET-WITHHELD",
                    "secret-hex":"SECRET-WITHHELD"}[mode]
                i=1 if mode=="midnight-tls" else 0
                self.assertEqual("NOT-ASSESSABLE",summary["status"])
                self.assertEqual(i+1,summary["attempted"])
                self.assertEqual(i,summary["scored"])
                self.assertEqual({"sequence":i,"reason":reason},summary["stop"])
                self.assertIsNone(summary["paired_comparisons"])
                self.assertEqual([] if mode=="stale-tls" else [0],calls)
                self.assertEqual(i+2,len(conns))
                self.assertEqual(("GET","/api/v1/key"),quota_conn.request.call_args.args)
                self.assertEqual(i*2+4,len(list(out.iterdir())))
                obs=trial.parse_json((out/p.name(i,"observation")).read_bytes())
                self.assertEqual(reason,obs["outcome"])
                if mode!="bad-contract":
                    self.assertIsNone(obs["response_hex"])
                    self.assertIsNone(obs["response_sha256"])
                    self.assertIsNone(obs["response_bytes"])
                else:
                    self.assertEqual(b'{"answers":{}}',bytes.fromhex(obs["response_hex"]))
                for artifact in out.iterdir():
                    self.assertNotIn(key.encode(),artifact.read_bytes())
                    self.assertNotIn(key.encode().hex().encode(),artifact.read_bytes())
                self.assertEqual(summary,p.audit(plan,pin,out)["summary"])

    def test_pilot_fixed_baseline(self):
        for lang in p.LANGS:
            rows=[(case,gold) for case,gold,_ in p.frozen() if case["language"]==lang]
            self.assertEqual(12,len(rows))
            n=exact=0
            for case,gold in rows:
                fields=c.gold_fields(gold)
                k=sum(m["option_0"]==fields[q] for q,m in case["option_mapping"].items())
                n+=k
                exact+=k==8
            self.assertEqual(40,n)
            self.assertEqual(0,exact)
