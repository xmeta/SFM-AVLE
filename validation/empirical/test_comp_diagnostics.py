import copy
import unittest

import diagnose_comp_pilot as d


def row():
    p1={"id":"p1","predicate":"see","arguments":[{"role":"agent","ref":"a"},{"role":"theme","ref":"b"}],
        "negated":False,"modality":"possible"}
    p2={"id":"p2","predicate":"help","arguments":[{"role":"agent","ref":"b"},{"role":"theme","ref":"c"}],
        "negated":True}
    gold={"schema":"sfm-avle-cmr/v1","entities":[{"id":x,"type":"entity"} for x in "abc"],
          "propositions":[p1,p2],"critical_features":["modality","negation"]}
    return {"item_id":"pair-comp-000","status":"EXACT-MATCH","gold":gold,"decoded_cmr":copy.deepcopy(gold)}


class DiagnosticsTests(unittest.TestCase):
    def test_exact_and_field_errors(self):
        r=row()
        self.assertTrue(all(v=="MATCH" for c in d.diagnose_row(r)["clauses"].values() for v in c.values()))
        r["status"]="NONMATCH"
        p,q=r["decoded_cmr"]["propositions"]
        del p["negated"]
        p["arguments"].reverse()
        p["predicate"]="help"
        del p["modality"]
        q["modality"]="possible"
        q["metadata"]={}
        out=d.diagnose_row(r)
        self.assertEqual({"structure":"MATCH",**dict.fromkeys(d.FIELDS,"MISMATCH")},out["clauses"]["p1"])
        self.assertEqual("MISMATCH",out["clauses"]["p2"]["modality"])
        self.assertIn("p1.negated",out["missing_fields"])
        self.assertEqual(2,len(out["extra_fields"]))

    def test_duplicate_missing_extra_and_abstain(self):
        r=row()
        r["status"]="NONMATCH"
        p,q=r["decoded_cmr"]["propositions"]
        r["decoded_cmr"]["propositions"]=[p,copy.deepcopy(p),dict(q,id="p3")]
        out=d.diagnose_row(r)
        self.assertEqual(1,out["missing_propositions"])
        self.assertEqual(1,out["extra_propositions"])
        self.assertEqual(1,out["duplicate_proposition_ids"])
        for c in out["clauses"].values():
            self.assertEqual({"structure":"MISMATCH",**dict.fromkeys(d.FIELDS,"NOT-ASSESSABLE")},c)
        for status in ("ABSTAIN","INVALID-RESPONSE"):
            r["status"],r["decoded_cmr"]=status,None
            out=d.diagnose_row(r)
            self.assertIsNone(out["missing_propositions"])
            self.assertTrue(all(v=="NOT-ASSESSABLE" for c in out["clauses"].values() for v in c.values()))

    def test_denominators_and_no_imputation(self):
        rows=[]
        for i in range(96):
            r=row()
            r.update(item_id=f"pair-comp-{i:03d}",surface="a",elapsed_seconds=1,
                     adapter_diagnostic={"usage":{"prompt_tokens":2,"completion_tokens":3,"total_tokens":5,"cost":0}})
            if i==0:
                r.update(status="ABSTAIN",decoded_cmr=None)
            elif i==1:
                r["status"]="NONMATCH"
                r["decoded_cmr"]["propositions"].pop()
            elif i==2:
                r["status"]="NONMATCH"
                del r["decoded_cmr"]["propositions"][0]["negated"]
            rows.append(r)
        report={"status":"COMPUTED","n_planned":96,"rows":rows,"exact_recovery_rate":93/96,"counts":{}}
        out=d.analyze_report(report)
        self.assertEqual({"MATCH":94,"MISMATCH":1,"NOT-ASSESSABLE":1,"assessable":95},out["clause_diagnostics"]["p1"]["negated"])
        self.assertEqual({"MATCH":94,"MISMATCH":0,"NOT-ASSESSABLE":2,"assessable":94},out["clause_diagnostics"]["p2"]["modality"])
        self.assertEqual(93/96,out["primary_exact_recovery_rate"])
        self.assertEqual(480,out["api_reported_usage"]["total_tokens"])
        report["rows"].pop()
        with self.assertRaises(ValueError):
            d.analyze_report(report)


if __name__=="__main__":
    unittest.main()
