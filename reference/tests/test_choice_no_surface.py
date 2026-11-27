import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from datetime import datetime,timezone,timedelta

from sfm_avle_ref import choice_no_surface as n, paired_choice as c, decoder_trial as trial, local_decoder as local


class NoSurfaceTests(TestCase):
    def response(self,case,tie=False):
        answers={}
        for q,m in case["option_mapping"].items():
            probs={k:float(k=="option_0") for k in m}
            if tie:
                probs={k:1/len(m) for k in m}
            answers[q]={"type":"choice","choice":"option_0","probabilities":probs}
        return local.json_bytes({"model":c.MODEL_ECHO,"provider":c.PROVIDER,"answers":answers,
            "usage":{"input_tokens":100,"output_tokens":8,"cost":0,"is_byok":False}})

    def test_fixed_wire_and_balanced_gold(self):
        rows=n.frozen()
        self.assertEqual(9,len(rows))
        for lang in n.LANGS:
            arm=[r for r in rows if r[0]["language"]==lang]
            self.assertEqual(1,len({r[2] for r in arm}))
            for case,gold,wire in arm:
                payload=json.loads(wire)
                self.assertEqual(c.case_for(lang,n.ITEMS[0],n.MISSING)["payload"],payload)
                self.assertEqual(12,len(gold))
                self.assertNotIn(case["item_id"],wire.decode())
                score=n.score_control(self.response(case),case,gold)
                self.assertEqual(40,score["correct_fields"])
                self.assertEqual(0,score["exact_items"])
                self.assertEqual(7/6,score["mean_question_brier"])
                tied=n.score_control(self.response(case,True),case,gold)
                self.assertEqual(0,tied["correct_fields"])
                self.assertEqual(8,tied["tied_questions"])
                self.assertAlmostEqual(7/12,tied["mean_question_brier"])

    def test_run_and_replay(self):
        for fail in (False,True):
            with self.subTest(fail=fail),TemporaryDirectory() as tmp:
                root=Path(tmp)
                plan=root/"plan.json"
                trial.publish_report(plan,n.prepare("test-control","fixture-only"))
                pin=trial.digest(plan.read_bytes())
                rows=n.frozen()
                out=root/"results"
                clock=[datetime(2026,11,27,12,tzinfo=timezone.utc)]
                calls=[]
                def advance(s):
                    clock[0]+=timedelta(seconds=s)
                def exchange(wire,key,guard):
                    guard()
                    i=len(calls)
                    case,gold,w=rows[i]
                    self.assertEqual(w,wire)
                    calls.append(wire)
                    advance(.2)
                    if fail and i==4:
                        return 429,b'{"error":"rate limit"}'
                    return 200,self.response(case,i==1)
                with patch.object(n,"now",lambda:clock[0]),patch.object(n.time,"sleep",advance), \
                    patch.object(n.remote,"api_key",return_value="fixture-secret"), \
                    patch.object(n.remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}), \
                    patch.object(n,"exchange",side_effect=exchange):
                    result=n.run(plan,pin,out,ack_public_cloud=True)
                    self.assertEqual(5 if fail else 9,len(calls))
                    with self.assertRaises(ValueError):
                        n.run(plan,pin,out,ack_public_cloud=True)
                self.assertEqual(result,n.audit(plan,pin,out)["summary"])
                self.assertIsNone(result["paired_comparisons"])
                self.assertEqual("NOT-ASSESSABLE" if fail else "COMPUTED",result["status"])
                if fail:
                    self.assertEqual({"sequence":4,"reason":"HTTP-STATUS"},result["stop"])
                    self.assertTrue(all(a["field_accuracy"] is None for a in result["arms"].values()))
                else:
                    self.assertEqual(5/12,result["arms"]["en"]["field_accuracy"])
                    self.assertEqual(80/288,result["arms"]["mini"]["field_accuracy"])
                    self.assertEqual(8,result["arms"]["mini"]["observed_tied_questions"])
                obs=out/n.name(0,"observation")
                raw=trial.parse_json(obs.read_bytes())
                raw["score"]["correct_fields"]=96
                obs.write_bytes(local.json_bytes(raw))
                with self.assertRaisesRegex(ValueError,"observation score mismatch"):
                    n.audit(plan,pin,out)

    def test_consent_and_pin(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            plan=root/"plan.json"
            trial.publish_report(plan,n.prepare("test-control","fixture-only"))
            pin=trial.digest(plan.read_bytes())
            with patch.object(n,"exchange") as send:
                with self.assertRaises(ValueError):
                    n.run(plan,pin,root/"no-consent")
                with self.assertRaises(ValueError):
                    n.run(plan,"0"*64,root/"wrong-pin",ack_public_cloud=True)
                send.assert_not_called()
