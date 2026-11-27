import json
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
                    self.assertTrue(all(v["field_accuracy"]==1 for v in summary["arms"].values()))
                    self.assertTrue(all(x["counts"]["both_match"]==12 for x in summary["paired_comparisons"]))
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
