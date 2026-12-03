import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sfm_avle_ref import x_evidence_report as x
from sfm_avle_ref.report import generate_minimum_report, scored_to_report_input
from sfm_avle_ref.engine import score_evaluation
from test_x_evidence_annex import fixture as old_fixture, raw


def fixture():
    base, old, annex = old_fixture(("S-AA",))
    profile=old["profile"]
    profile["required_text_channels"]=[]
    source={"profile":profile,"leu":copy.deepcopy(base["leu"]),
            "evaluation_date":old["evaluation_date"],
            "applicability":dict.fromkeys(x.METRICS,"REQUIRED"),
            "formal":{k:{"status":"COMPLETE","evidence_kind":"SYNTHETIC",
                         "components":old["observations"][k],
                         "refs":dict.fromkeys(("protocol","benchmark_gold","coverage"),"a"*64)}
                      for k in ("X1","X2")},
            "planned_cells":{},"cells":{}}
    for cell_id,app,value in (("r1","REQUIRED",.25),("r2","REQUIRED",1.),("o1","OPTIONAL",.81)):
        plan={"applicability":app,"channel":"S-AA","condition_id":"clean-"+cell_id,
              "speaker_population_id":"speaker-pool","listener_population_id":"listener-pool",
              "planned":dict.fromkeys(x.a.DIRECTIONS,16)}
        directions={}
        for d,row in annex["slots"]["S-AA"]["directions"].items():
            directions[d]={k:copy.deepcopy(row[k]) for k in ("speaker","listener")}
            directions[d].update(date=source["evaluation_date"],evidence_kind="SYNTHETIC",
                                 observed=16,missing=0,failures=0,missing_reasons={},
                                 failure_reasons={},fidelity=value,refs=dict.fromkeys(x.REFS,"b"*64))
            directions[d]["refs"]["records"]=x.a.digest((cell_id+":"+d).encode())
        plan["role_identities"]={k:{f:v for f,v in directions["T->A"][k].items()
                                    if f!="settings_sha256"} for k in ("speaker","listener")}
        source["planned_cells"][cell_id]=plan
        source["cells"][cell_id]=directions
    base["sfm_avle"]["required_text_channels"]=[]
    base["modality_interoperability"]["X3"]["q"]=.5
    return generate_minimum_report(base,repo=x.ROOT),source


def evaluate(b,s):
    br,sr=raw(b),raw(s)
    m={"schema":x.SCHEMA,"base_report_sha256":x.a.digest(br),"source_input_sha256":x.a.digest(sr)}
    return x.validate(br,sr,raw(m))


def missing(row,n=4):
    row.update(observed=16-n,missing=n,missing_reasons={"NOT-RECORDED":n},fidelity=None)


class XEvidenceReportTest(unittest.TestCase):
    def test_multiple_cells_and_optional(self):
        b,s=fixture()
        v=evaluate(b,s)
        e=v["ecosystem"]
        self.assertEqual(e["status"],"COMPLETE")
        self.assertAlmostEqual(e["base_q"],.5)
        self.assertAlmostEqual(e["cells"]["o1"]["cell_q"],.81)
        missing(s["cells"]["o1"]["A->T"])
        v=evaluate(b,s)
        self.assertEqual(v["ecosystem"]["status"],"COMPLETE")
        self.assertEqual(v["ecosystem"]["cells"]["o1"]["status"],"INCOMPLETE")
        self.assertEqual(v["ecosystem"]["base_q"],.5)
        self.assertEqual(len(v["ecosystem"]["model_family_coverage"]),8)
        self.assertEqual(v["validation"]["provenance"],"NOT-VERIFIED")
        rendered=x.render(v)
        for part in ("Intrinsic cross-modal suitability","Current ecosystem interoperability",
                     "r1 / S-AA / clean","r2 / S-AA / clean","o1 / S-AA / clean",
                     "SYNTHETIC-provider","2000-01-01","OPTIONAL","INCOMPLETE",
                     "LIMITED-MODEL-COVERAGE","PROVENANCE NOT VERIFIED"):
            self.assertIn(part,rendered)

    def test_required_missing_and_zero(self):
        b,s=fixture()
        missing(s["cells"]["r1"]["T->A"])
        with self.assertRaisesRegex(ValueError,"base quality mismatch"):
            evaluate(b,s)
        b["modality_interoperability"]["X3"]["q"]=None
        self.assertEqual(evaluate(b,s)["ecosystem"]["status"],"INCOMPLETE")
        b,s=fixture()
        s["cells"]["r1"]["T->A"]["fidelity"]=0
        b["modality_interoperability"]["X3"]["q"]=0
        self.assertEqual(evaluate(b,s)["ecosystem"]["base_q"],0)
        b,s=fixture()
        for k in ("r1","r2"):
            for row in s["cells"][k].values():
                missing(row,16)
        b["modality_interoperability"]["X3"]["q"]=None
        self.assertEqual(evaluate(b,s)["ecosystem"]["status"],"NOT-ASSESSED")

    def test_optional_and_na(self):
        b,s=fixture()
        s["profile"]["required_metrics"].remove("X3")
        s["profile"]["required_empirical_cross_modal_channels"]=[]
        b["sfm_avle"]["required_empirical_cross_modal_channels"]=[]
        b["modality_interoperability"]["X3"]["q"]=None
        s["applicability"]["X3"]="OPTIONAL"
        for k in ("r1","r2"):
            s["planned_cells"][k]["applicability"]="OPTIONAL"
        v=evaluate(b,s)
        self.assertIsNone(v["ecosystem"]["base_q"])
        self.assertEqual(v["ecosystem"]["status"],"COMPLETE")
        s["applicability"]["X3"]="N/A"
        with self.assertRaisesRegex(ValueError,"N/A X3 coverage"):
            evaluate(b,s)
        s["planned_cells"].clear()
        s["cells"].clear()
        self.assertEqual(evaluate(b,s)["ecosystem"]["status"],"N/A")
        s["profile"]["required_metrics"].remove("X2")
        s["applicability"]["X2"]="N/A"
        s["formal"]["X2"].update(status="N/A",components=dict.fromkeys(x.a.FORMAL["X2"]),refs=None)
        b["modality_interoperability"]["X2"]["q"]=None
        self.assertEqual(evaluate(b,s)["intrinsic_formal"]["X2"]["status"],"N/A")

    def test_role_and_scope_controls(self):
        b,s=fixture()
        row=s["cells"]["r1"]["T->A"]
        row["speaker"]["family"]="other"
        with self.assertRaisesRegex(ValueError,"direction role identity mismatch"):
            evaluate(b,s)
        s["cells"]["r1"]["A->T"]["speaker"]["family"]="other"
        with self.assertRaisesRegex(ValueError,"planned role identity mismatch"):
            evaluate(b,s)
        s["planned_cells"]["r1"]["role_identities"]["speaker"]["family"]="other"
        for row in s["cells"]["r1"].values():
            row["speaker"].update(version="UNKNOWN",version_unknown_reason="not disclosed")
        s["planned_cells"]["r1"]["role_identities"]["speaker"].update(
            version="UNKNOWN",version_unknown_reason="not disclosed")
        v=evaluate(b,s)
        self.assertIn("UNKNOWN version: not disclosed",x.render(v))
        s["planned_cells"]["r1"]["channel"]="S-TT"
        with self.assertRaisesRegex(ValueError,"cell applicability/channel"):
            evaluate(b,s)

    def test_invalid_inputs(self):
        b,s=fixture()
        cases=[
            (lambda b,s:s["cells"].pop("r1"),"planned cell census"),
            (lambda b,s:s["cells"]["r1"].pop("A->T"),"cell directions"),
            (lambda b,s:s["cells"]["r1"]["T->A"].update(observed=True),"integer count"),
            (lambda b,s:s["cells"]["r1"]["T->A"].update(failures=1),"reason count total"),
            (lambda b,s:s["cells"]["r1"]["T->A"]["refs"].pop("records"),"artifact reference fields"),
            (lambda b,s:s["cells"]["r1"]["T->A"].update(evidence_kind="EMPIRICAL"),"mixed cell evidence"),
            (lambda b,s:s["leu"].update(language_name="bad\u202e"),"unsafe display string"),
            (lambda b,s:s["leu"].update(language_name="other"),"LEU mismatch"),
            (lambda b,s:b["modality_interoperability"]["X3"].update(by_speech_channel_population_cell=[]),
             "legacy cell map type"),
            (lambda b,s:b["modality_interoperability"]["X1"].update(neutral_structure_agreement=.5),
             "base quality mismatch"),
            (lambda b,s:s["formal"]["X1"].update(status="INCOMPLETE"),"formal state"),
        ]
        for change,reason in cases:
            cb,cs=copy.deepcopy((b,s))
            change(cb,cs)
            with self.subTest(reason=reason),self.assertRaisesRegex(ValueError,reason):
                evaluate(cb,cs)

    def test_optional_formal_actual_scoring_path(self):
        for metric in ("X1","X2"):
            with self.subTest(metric=metric):
                _,s=fixture()
                _,old,_=old_fixture(("S-AA",))
                # Use the actual scorer without the optional metric or X3;
                # keep their observed evidence in the separate source.
                s["profile"]["required_metrics"].remove(metric)
                s["profile"]["required_metrics"].remove("X3")
                s["profile"]["required_empirical_cross_modal_channels"]=[]
                s["applicability"][metric]="OPTIONAL"
                s["applicability"]["X3"]="OPTIONAL"
                for plan in s["planned_cells"].values():
                    plan["applicability"]="OPTIONAL"
                old["profile"]=copy.deepcopy(s["profile"])
                old["leu"]=copy.deepcopy(s["leu"])
                inp=scored_to_report_input(old,score_evaluation(old))
                inp["leu"]=copy.deepcopy(s["leu"])
                b=generate_minimum_report(inp,repo=x.ROOT)
                record=b["modality_interoperability"][metric]
                self.assertIsNone(record["q"])
                v=evaluate(b,s)["intrinsic_formal"][metric]
                self.assertEqual(v["status"],"COMPLETE")
                self.assertIsNone(v["base_q"])
                self.assertEqual(v["components"],s["formal"][metric]["components"])
                # A recorded optional base score is checked, never replaced.
                expected=1.0 if metric=="X1" else .5
                record["q"]=expected
                self.assertEqual(evaluate(b,s)["intrinsic_formal"][metric]["base_q"],expected)
                record["q"]=.25
                with self.assertRaisesRegex(ValueError,"base quality mismatch"):
                    evaluate(b,s)
                record["q"]=None
                key=x.a.FORMAL[metric][0]
                # An explicitly recorded conflicting raw component is not ignored.
                record[key]=.25
                with self.assertRaisesRegex(ValueError,"base quality mismatch"):
                    evaluate(b,s)

    def test_formal_state_and_base_score_matrix(self):
        for metric in ("X1","X2"):
            for app in x.APPS:
                for present in range(3):
                    if app=="N/A" and present:
                        continue
                    with self.subTest(metric=metric,app=app,present=present):
                        b,s=fixture()
                        if app!="REQUIRED":
                            s["profile"]["required_metrics"].remove(metric)
                        s["applicability"][metric]=app
                        decl=s["formal"][metric]
                        keys=x.a.FORMAL[metric]
                        for k in keys[present:]:
                            decl["components"][k]=None
                        decl["status"]=("N/A" if app=="N/A" else
                                        ("NOT-ASSESSED","INCOMPLETE","COMPLETE")[present])
                        if app=="N/A":
                            decl["refs"]=None
                        record=b["modality_interoperability"][metric]
                        expected=(1.0 if metric=="X1" else .5) if present==2 else None
                        for base_q in (None,expected,.25):
                            record["q"]=base_q
                            permitted=(base_q==expected or
                                       (app=="OPTIONAL" and present==2 and base_q is None))
                            if permitted:
                                result=evaluate(b,s)["intrinsic_formal"][metric]
                                self.assertEqual(result["status"],decl["status"])
                                self.assertEqual(result["base_q"],base_q)
                            else:
                                with self.assertRaisesRegex(ValueError,"base quality mismatch"):
                                    evaluate(b,s)

    def test_raw_binding_and_contract(self):
        b,s=fixture()
        br,sr=raw(b),raw(s)
        m=raw({"schema":x.SCHEMA,"base_report_sha256":x.a.digest(br),
               "source_input_sha256":x.a.digest(sr)})
        with self.assertRaisesRegex(ValueError,"base report digest"):
            x.validate(br+b" ",sr,m)
        with self.assertRaisesRegex(ValueError,"source input digest"):
            x.validate(br,sr+b" ",m)
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"contract.json"
            p.write_bytes(x.PATH.read_bytes()+b" ")
            with patch.object(x,"PATH",p),self.assertRaisesRegex(ValueError,"contract changed"):
                x.contract()


if __name__=="__main__":
    unittest.main()
