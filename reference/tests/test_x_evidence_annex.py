import copy
import json
import unittest
from math import sqrt
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from sfm_avle_ref import x_evidence_annex as x
from sfm_avle_ref.engine import score_evaluation
from sfm_avle_ref.report import scored_to_report_input


def raw(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True)+"\n").encode()


def fixture(channels=("S-AA",)):
    profile={"profile_id":"SYNTHETIC-X","mode":"CUSTOM",
             "calibration_id":"SYNTHETIC-CAL/1.0","calibration_equivalence_id":"SYNTHETIC-CAL/1",
             "required_metrics":["X1","X2","X3"],
             "required_cross_modal_directions":["T->PHI","PHI->T"],
             "required_empirical_cross_modal_channels":list(channels),
             "required_speech_channels":[*channels,"S-TT"]}
    source={"profile":profile,"evaluation_date":"2000-01-01","observations":{
        "X1":{"neutral_structure_agreement":1,"semantic_correctness":1},
        "X2":{"text_roundtrip":0.5,"phonology_roundtrip":0.5},
        "X3":{"cells":{ch:{"text_to_acoustic":0.25 if i==0 else 1,
                          "acoustic_to_text":0.25 if i==0 else 1}
                      for i,ch in enumerate(channels)}}}}
    base=scored_to_report_input(source,score_evaluation(source))
    base["sfm_avle"]["version"]="3.8.0"
    base["leu"]={"language_name":"SYNTHETIC-L","language_version":"1"}
    def system(kind,who):
        if kind=="HUMAN":
            return {"kind":kind,"population_protocol_id":"SYNTHETIC-"+who,
                    "settings_sha256":"a"*64}
        return {"kind":kind,"provider":"SYNTHETIC-provider","model":"SYNTHETIC-"+who,
                "version":"v1","version_unknown_reason":None,"family":"SYNTHETIC-"+who,
                "settings_sha256":"a"*64}
    def row(ch):
        s,l=x.CHANNELS[ch]
        return {"speaker":system(s,"speaker"),"listener":system(l,"listener"),
                "planned":16,"observed":16,"missing":0,"failures":4,
                "benchmark_id":"SYNTHETIC-B","gold_sha256":"b"*64,
                "records_sha256":"c"*64,"procedure_sha256":"d"*64,
                "uncertainty_method":"SYNTHETIC-DESCRIPTIVE"}
    annex={"schema":x.SCHEMA,"evidence_status":"SYNTHETIC",
           "formal_protocol_sha256":"e"*64,"formal_gold_sha256":"f"*64,
           "formal_coverage_id":"SYNTHETIC-16",
           "slots":{ch:{"acoustic_condition_id":"SYNTHETIC-clean",
                        "directions":{d:row(ch) for d in x.DIRECTIONS}} for ch in channels}}
    return base,source,annex


def evaluate(base,source,annex):
    b,s=raw(base),raw(source)
    return x.validate(b,s,raw({**annex,"base_report_sha256":x.digest(b),
                               "source_input_sha256":x.digest(s)}))


class XEvidenceAnnexTest(unittest.TestCase):
    def test_real_scoring_output_bridge_and_render(self):
        b,s,a=fixture(("S-HH","S-AA"))
        self.assertEqual(set(b["modality_interoperability"]["X1"]),{"q"})
        self.assertEqual(set(b["modality_interoperability"]["X3"]),{"q"})
        v=evaluate(b,s,a)
        self.assertEqual(v["intrinsic_formal"]["metrics"]["X2"]["base_q"],0.5)
        self.assertAlmostEqual(v["ecosystem"]["base_x3_q"],0.5)
        self.assertEqual(v["ecosystem"]["model_coverage"],"LIMITED-MODEL-COVERAGE")
        self.assertEqual(v["ecosystem"]["family_counts"],{"speaker":1,"listener":1})
        self.assertEqual(v["temporal_stability"],"NOT-ASSESSED")
        self.assertEqual(v["provenance"],"NOT-VERIFIED")
        rendered=x.render(v)
        for part in ("Intrinsic formal interoperability","Ecosystem-dependent",
                     "S-HH","S-AA","2000-01-01","T->A","A->T","SYNTHETIC-provider",
                     "SYNTHETIC-speaker / v1","PROVENANCE NOT VERIFIED","NOT-ASSESSED"):
            self.assertIn(part,rendered)

    def test_missing_direction_and_unknown_version(self):
        b,s,a=fixture()
        row=a["slots"]["S-AA"]["directions"]["A->T"]
        row.update(observed=12,missing=4)
        row["listener"].update(version="UNKNOWN",version_unknown_reason="provider withheld")
        s["observations"]["X3"]["cells"]["S-AA"]["acoustic_to_text"]=None
        b["modality_interoperability"]["X3"]["q"]=None
        v=evaluate(b,s,a)
        self.assertEqual(v["ecosystem"]["status"],"INCOMPLETE")
        self.assertIsNone(v["ecosystem"]["base_x3_q"])
        self.assertTrue(v["ecosystem"]["unknown_ai_version"])
        self.assertIn("UNKNOWN version: provider withheld",x.render(v))
        self.assertIn("missing=4",x.render(v))
        for key,val in (("q",0.25),):
            b["modality_interoperability"]["X3"][key]=val
            with self.assertRaisesRegex(ValueError,"incomplete X3"):
                evaluate(b,s,a)
        b["modality_interoperability"]["X3"]["q"]=None
        s["observations"]["X3"]["cells"]["S-AA"]["acoustic_to_text"]=0.5
        with self.assertRaisesRegex(ValueError,"incomplete direction"):
            evaluate(b,s,a)

    def test_reject_disagreement_and_malformed_slots(self):
        b,s,a=fixture()
        cases=[
            (lambda b,s,a:b["modality_interoperability"]["X1"].update(q=.5),"base quality mismatch"),
            (lambda b,s,a:b["modality_interoperability"]["X2"].update(text_roundtrip=1),"base quality mismatch"),
            (lambda b,s,a:b["modality_interoperability"]["X3"].update(q=.5),"base quality mismatch"),
            (lambda b,s,a:b["sfm_avle"]["calibration"].update(calibration_id="OTHER"),"calibration mismatch"),
            (lambda b,s,a:a["slots"].clear(),"slot coverage"),
            (lambda b,s,a:a["slots"]["S-AA"]["directions"].pop("A->T"),"slot directions"),
            (lambda b,s,a:a["slots"]["S-AA"]["directions"]["T->A"].update(planned=True),"integer count"),
            (lambda b,s,a:a["slots"]["S-AA"]["directions"]["T->A"].update(missing=1),"denominator"),
            (lambda b,s,a:a["slots"]["S-AA"]["directions"]["T->A"]["speaker"].update(kind="HUMAN"),"role mismatch"),
            (lambda b,s,a:a["slots"]["S-AA"]["directions"]["T->A"]["speaker"].update(version="UNKNOWN"),"unknown version reason"),
            (lambda b,s,a:a["slots"]["S-AA"]["directions"]["T->A"].update(fidelity=1),"direction fields"),
            (lambda b,s,a:s["observations"]["X3"]["cells"].update({"S-TT":{"text_to_acoustic":1,"acoustic_to_text":1}}),"source cell coverage"),
        ]
        for change,reason in cases:
            args=copy.deepcopy((b,s,a))
            change(*args)
            with self.subTest(reason=reason),self.assertRaisesRegex(ValueError,reason):
                evaluate(*args)

    def test_exact_bytes_and_strict_json(self):
        b,s,a=fixture()
        br,sr=raw(b),raw(s)
        ar=raw({**a,"base_report_sha256":x.digest(br),"source_input_sha256":x.digest(sr)})
        with self.assertRaisesRegex(ValueError,"base report digest"):
            x.validate(br+b" ",sr,ar)
        with self.assertRaisesRegex(ValueError,"source input digest"):
            x.validate(br,sr+b" ",ar)
        for v in (b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e999}'):
            with self.assertRaises(ValueError):
                x.load(v)

    def test_human_and_legacy_cells(self):
        b,s,a=fixture(("S-HH",))
        v=evaluate(b,s,a)
        self.assertEqual(v["ecosystem"]["model_coverage"],"NOT-APPLICABLE")
        self.assertEqual(v["ecosystem"]["family_counts"],{})
        b["modality_interoperability"]["X3"]["by_speech_channel_population_cell"]=copy.deepcopy(
            s["observations"]["X3"]["cells"])
        self.assertEqual(evaluate(b,s,a)["ecosystem"]["status"],"COMPLETE")
        b["modality_interoperability"]["X3"]["by_speech_channel_population_cell"]["S-HH"]["text_to_acoustic"]=1
        with self.assertRaisesRegex(ValueError,"base quality mismatch"):
            evaluate(b,s,a)
        b,s,a=fixture(("S-HA",))
        a["slots"]["S-HA"]["directions"]["T->A"]["speaker"]["model"]="DUMMY"
        with self.assertRaisesRegex(ValueError,"human role fields"):
            evaluate(b,s,a)

    def test_calibration_identity_fields(self):
        b,s,a=fixture()
        cal=b["sfm_avle"]["calibration"]
        profile=s["profile"]
        self.assertEqual(evaluate(b,s,a)["calibration_checks"]["fields"]["canonical_manifest_sha256"],
                         "UNDECLARED")
        # All declared source fields must be present and identical in the
        # base report. Recompute both raw digests for every counterexample.
        for key in (*x.CAL_ID_FIELDS,*x.CAL_HASH_FIELDS):
            first,second=("a"*64,"b"*64) if key in x.CAL_HASH_FIELDS else ("identity-A","identity-B")
            for other in (second,None):
                with self.subTest(key=key,other=other):
                    cb,cs,ca=copy.deepcopy((b,s,a))
                    cs["profile"][key]=first
                    cb["sfm_avle"]["calibration"][key]=other
                    with self.assertRaisesRegex(ValueError,"calibration mismatch: "+key):
                        evaluate(cb,cs,ca)
            cb,cs,ca=copy.deepcopy((b,s,a))
            cs["profile"][key]=first
            cb["sfm_avle"]["calibration"].pop(key,None)
            with self.assertRaisesRegex(ValueError,"calibration mismatch: "+key):
                evaluate(cb,cs,ca)
            cal[key]=profile[key]=first
        checks=evaluate(b,s,a)["calibration_checks"]
        self.assertTrue(all(checks["fields"][k]=="MATCHED"
                            for k in (*x.CAL_ID_FIELDS,*x.CAL_HASH_FIELDS)))
        self.assertEqual(checks["artifact_resolution"],"NOT-VERIFIED")
        self.assertEqual(checks["certification_identity"],"NOT-VERIFIED")
        profile.pop("canonical_manifest_sha256")
        v=evaluate(b,s,a)
        self.assertEqual(v["calibration_checks"]["fields"]["canonical_manifest_sha256"],
                         "BASE-ONLY-UNVERIFIED")
        self.assertIn("BASE-ONLY-UNVERIFIED",x.render(v))
        for key,value in (("canonical_manifest_sha256","not-a-hash"),("budget_registry_id",False)):
            cb,cs,ca=copy.deepcopy((b,s,a))
            cb["sfm_avle"]["calibration"][key]=cs["profile"][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                evaluate(cb,cs,ca)

    def test_calibration_modes_and_deviations(self):
        b,s,a=fixture()
        cal=b["sfm_avle"]["calibration"]
        profile=s["profile"]
        for mode in ("CUSTOM","CANONICAL"):
            cal["mode"]=profile["mode"]=mode
            self.assertEqual(evaluate(b,s,a)["calibration_checks"]["fields"]["mode"],"MATCHED")
        cal["mode"]=profile["mode"]="MODIFIED"
        with self.assertRaisesRegex(ValueError,"unsupported calibration mode"):
            evaluate(b,s,a)
        cal["mode"]=profile["mode"]="CUSTOM"
        cal["deviations"]=profile["deviations"]=[{"field":"example","value":1}]
        self.assertEqual(evaluate(b,s,a)["calibration_checks"]["fields"]["deviations"],"MATCHED")
        profile["deviations"]=[{"field":"example","value":True}]
        with self.assertRaisesRegex(ValueError,"calibration mismatch: deviations"):
            evaluate(b,s,a)
        profile["deviations"]=None
        with self.assertRaisesRegex(ValueError,"calibration deviations type"):
            evaluate(b,s,a)
        profile["deviations"]=cal["deviations"]
        cal["mode"]=profile["mode"]="CANONICAL"
        with self.assertRaisesRegex(ValueError,"canonical calibration deviations"):
            evaluate(b,s,a)

    def test_legacy_cell_map_type(self):
        b,s,a=fixture()
        record=b["modality_interoperability"]["X3"]
        key="by_speech_channel_population_cell"
        self.assertEqual(evaluate(b,s,a)["ecosystem"]["status"],"COMPLETE")
        for bad in ([],False,0,"",None,["S-AA"],True):
            record[key]=bad
            with self.subTest(bad=bad),self.assertRaisesRegex(ValueError,"legacy cell map type"):
                evaluate(b,s,a)
        record[key]={}
        self.assertEqual(evaluate(b,s,a)["ecosystem"]["status"],"COMPLETE")
        record[key]=copy.deepcopy(s["observations"]["X3"]["cells"])
        self.assertEqual(evaluate(b,s,a)["ecosystem"]["status"],"COMPLETE")
        record[key]["S-AA"]["text_to_acoustic"]=1
        with self.assertRaisesRegex(ValueError,"base quality mismatch"):
            evaluate(b,s,a)
        del record[key]
        self.assertEqual(evaluate(b,s,a)["ecosystem"]["status"],"COMPLETE")

    def test_contract_change(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"contract.json"
            path.write_bytes(x.PATH.read_bytes()+b" ")
            with patch.object(x,"PATH",path),self.assertRaisesRegex(ValueError,"contract changed"):
                x.contract()


if __name__=="__main__":
    unittest.main()
