import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sfm_avle_ref import paired_scope_pilot as p


SOURCE={"execution_commit":"a"*40,"reference_source_sha256":"b"*64}


def raw(row):
    answers={}
    for q,m in row["option_mapping"].items():
        correct=next(k for k,v in m.items() if v==row["gold"][q])
        answers[q]={"type":"choice","choice":correct,
                    "probabilities":{k:float(k==correct) for k in m}}
    return p.local.json_bytes({"model":p.old.MODEL_ECHO,"provider":p.old.PROVIDER,
        "answers":answers,"usage":{"input_tokens":100,"output_tokens":4,"cost":0,"is_byok":False}})


class ScopePilotTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.identity=patch.object(p.pilot,"identity",return_value=SOURCE)
        self.identity.start()
        self.addCleanup(self.identity.stop)
        self.output=self.root/"out"
        self.value=p.prepare("scope-pilot-test","registration-test",self.output)
        self.path=self.root/"plan.json"
        self.path.write_bytes(p.plan.encoded(self.value))
        self.pin=p.plan.digest(self.path.read_bytes())

    def test_fixed_coverage_and_pin(self):
        v=self.value
        self.assertEqual(len(v["rows"]),48)
        self.assertEqual(len({r["case_id"] for r in v["rows"]}),48)
        for lang in p.LANGS:
            rows=[r for r in v["rows"] if r["language"]==lang]
            self.assertEqual(len(rows),16)
            for q in p.scope.FIELDS:
                self.assertEqual(len({r["gold"][q] for r in rows}),2)
                self.assertEqual(sum(r["gold"][q]==rows[0]["gold"][q] for r in rows),8)
        self.assertEqual(p.verify(self.path,self.pin)[0],v)
        v["rows"].reverse()
        self.path.write_bytes(p.plan.encoded(v))
        for pin in (self.pin,p.plan.digest(self.path.read_bytes())):
            with self.assertRaises(ValueError):
                p.verify(self.path,pin)

    def execute(self,fail_at=None):
        rows=self.value["rows"]
        sent=[]
        base=datetime(2026,1,1,tzinfo=timezone.utc)
        ticks=iter(base+timedelta(seconds=11*i) for i in range(1000))
        def exchange(wire,key,before_send):
            i=len(sent)
            before_send()
            self.assertEqual(wire,rows[i]["payload_utf8"].encode("utf-8"))
            sent.append(wire)
            return (429,b'{}') if i==fail_at else (200,raw(rows[i]))
        out=self.output
        with patch.object(p.pilot,"now",side_effect=lambda:next(ticks)), \
             patch.object(p.time,"sleep"), \
             patch.object(p.remote,"api_key",return_value="test-key-not-in-body"), \
             patch.object(p.remote,"fetch_free_quota",return_value={"used":0,"limit":100,"remaining":100}), \
             patch.object(p.pilot,"exchange",side_effect=exchange):
            with self.assertRaises(ValueError):
                p.run(self.path,self.pin,out)
            self.assertFalse(out.exists())
            result=p.run(self.path,self.pin,out,ack_public_cloud=True)
            n=len(sent)
            with self.assertRaisesRegex(ValueError,"already consumed"):
                p.run(self.path,self.pin,out,ack_public_cloud=True)
            with self.assertRaisesRegex(ValueError,"registered location"):
                p.run(self.path,self.pin,self.root/"other",ack_public_cloud=True)
            self.assertEqual(len(sent),n)
            self.assertFalse((self.root/"other").exists())
            p.remote.fetch_free_quota.assert_called_once()
        self.assertEqual(p.audit(self.path,self.pin,out),result)
        return result,sent,out

    def test_preflight_reserves_registered_location(self):
        with patch.object(p.remote,"api_key",return_value="test-key"), \
             patch.object(p.remote,"fetch_free_quota",return_value={"used":60,"limit":100,"remaining":40}) as quota, \
             patch.object(p.pilot,"exchange") as exchange:
            with self.assertRaisesRegex(ValueError,"insufficient or stale quota"):
                p.run(self.path,self.pin,self.output,ack_public_cloud=True)
            self.assertEqual(json.loads((self.output/"preflight-failure.json").read_bytes()),
                             {"plan_sha256":self.pin,"status":"NOT-STARTED",
                              "reason":"INSUFFICIENT-OR-STALE-QUOTA"})
            for out in (self.output,self.root/"other"):
                with self.assertRaises(ValueError):
                    p.run(self.path,self.pin,out,ack_public_cloud=True)
            quota.assert_called_once()
            exchange.assert_not_called()

    def test_full_mocked_run(self):
        result,sent,out=self.execute()
        self.assertEqual(len(sent),48)
        self.assertEqual(result["status"],"COMPUTED")
        for arm in result["arms"].values():
            self.assertEqual(arm["overall"]["exact_rate"],1)
            self.assertEqual(arm["overall"]["n_questions"],64)
            for d in arm["minimal_pairs"].values():
                self.assertEqual(d["both_endpoints_correct"],8)
                self.assertEqual(d["expected_relation_correct"],8)
        obs=out/"000-observation.json"
        v=json.loads(obs.read_bytes())
        v["response_sha256"]="0"*64
        obs.write_bytes(p.local.json_bytes(v))
        with self.assertRaises(ValueError):
            p.audit(self.path,self.pin,out)

    def test_stop_first_and_no_partial_comparison(self):
        result,sent,out=self.execute(4)
        self.assertEqual(len(sent),5)
        self.assertEqual(result["status"],"NOT-ASSESSABLE")
        self.assertEqual(result["scored"],4)
        self.assertEqual(result["stop"],{"sequence":4,"reason":"HTTP-STATUS"})
        self.assertIsNone(result["arms"])
        (out/"005-attempt.json").write_bytes(b'{}')
        with self.assertRaises(ValueError):
            p.audit(self.path,self.pin,out)


    def test_secret_echo_is_withheld_and_stops_run(self):
        secret = "test-secret-key-echo"
        base = datetime(2026, 1, 1, tzinfo=timezone.utc)
        ticks = iter(base + timedelta(seconds=11 * i) for i in range(100))
        with patch.object(p.pilot, "now", side_effect=lambda: next(ticks)),              patch.object(p.time, "sleep"),              patch.object(p.remote, "api_key", return_value=secret),              patch.object(p.remote, "fetch_free_quota", return_value={"used": 0, "limit": 100, "remaining": 100}),              patch.object(p.pilot, "exchange", return_value=(200, f'{{"echo":"{secret}"}}'.encode())):
            result = p.run(self.path, self.pin, self.output, ack_public_cloud=True)
        self.assertEqual(result["status"], "NOT-ASSESSABLE")
        self.assertEqual(result["attempted"], 1)
        self.assertEqual(result["scored"], 0)
        self.assertEqual(result["stop"], {"sequence": 0, "reason": "SECRET-WITHHELD"})
        obs_path = self.output / "000-observation.json"
        obs = json.loads(obs_path.read_bytes())
        self.assertIsNone(obs["response_hex"])
        self.assertIsNone(obs["response_sha256"])
        self.assertNotIn(secret, obs_path.read_text())
        self.assertEqual(p.audit(self.path, self.pin, self.output), result)


if __name__=="__main__":
    unittest.main()
