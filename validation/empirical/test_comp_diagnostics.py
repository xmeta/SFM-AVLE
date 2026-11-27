import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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


# Generate synthetic reports with the actual pinned reference runner in an
# isolated child. Only adapter responses, quota and pacing are mocked.
# Reuse #51's existing fixture helper, not a new report format or evaluator.
FIXTURE = """
import json,sys,subprocess,os
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
ref,root=map(Path,sys.argv[1:])
sys.path[:0]=[str(ref/"reference"),str(ref/"reference/tests")]
from sfm_avle_ref import decoder_trial as trial,local_decoder as local,openrouter_study as remote
from test_openrouter_study import fixture_config,OpenRouterStudyTests
identity=trial.execution_identity()
files=remote.prepare_files(local.json_bytes(fixture_config()),b"synthetic diagnostic fixture",
    study_id="diagnostic-fixture",preregistration_id="fixture",timeout_seconds=10,
    order=["mini","ja","en"],schedule="same-utc-day",corpus_id="PAIR-COMP/1.0.0")
bundle=root/"study"
remote.paired.write_bundle(bundle,files)
pin=trial.digest(files[remote.MANIFEST])
calls,fake=OpenRouterStudyTests().fake_subprocess(files)
def child(argv,**kwargs):
    r=fake(argv,**kwargs)
    lang=argv[argv.index("--language")+1]
    index=(len(calls)-1)%96
    if lang=="mini" and index==0:
        return subprocess.CompletedProcess(argv,0,b"bad JSON",r.stderr)
    if lang=="ja" and index in (1,2):
        obj=json.loads(r.stdout)
        del obj["cmr"]["propositions"][0]["negated"]
        return subprocess.CompletedProcess(argv,0,local.json_bytes(obj),r.stderr)
    return r
start=datetime(2026,11,27,1,0,tzinfo=timezone.utc)
for i in range(3):
    with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-secret"}),patch.object(trial,"execution_identity",return_value=identity),patch.object(trial.subprocess,"run",side_effect=child),patch.object(trial.time,"sleep"),patch.object(remote,"utcnow",return_value=start+timedelta(minutes=10*i)),patch.object(remote,"fetch_free_quota",return_value={"used":0,"limit":1000,"remaining":1000}):
        assert remote.run_arm(bundle,pin,ack_public_cloud=True)["status"]=="COMPUTED"
print(json.dumps({"pin":pin,"source":identity["reference_source_sha256"],"summary":remote.summarize(bundle,pin)}))
"""


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # CI supplies a separate checkout of the exact production reference.
        # Local runs must supply it too; never substitute a current checkout.
        cls.ref=Path(os.environ["SFM_DIAGNOSTIC_TEST_REFERENCE"]).resolve()
        d.verify_reference(cls.ref)
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)
        proc=subprocess.run([sys.executable,"-I","-B","-c",FIXTURE,str(cls.ref),str(cls.root)],
                            cwd=cls.ref,env=d.clean_env(),capture_output=True,text=True,check=True)
        cls.fixture=json.loads(proc.stdout)
        assert cls.fixture["source"]==d.SOURCE_PIN
        cls.bundle=cls.root/"study"
        cls.results=cls.root/"study.results"

    def copy_study(self, root, complete=False, marker=False):
        bundle=root/"study"
        shutil.copytree(self.bundle,bundle)
        results=root/"study.results"
        results.mkdir()
        for lang in ("mini","ja","en") if complete else ("mini",):
            for suffix in ("-started.json","-report.json"):
                name=lang+suffix
                shutil.copyfile(self.results/name,results/name)
        if marker and not complete:
            shutil.copyfile(self.results/"ja-started.json",results/"ja-started.json")
        return bundle,results

    def test_partial_and_complete_real_reference(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(d,"STUDY_PIN",self.fixture["pin"]):
            bundle,results=self.copy_study(Path(tmp),marker=True)
            before=d.capture(bundle)
            out=d.run(bundle,self.ref)
            self.assertEqual(before,d.capture(bundle))
            self.assertEqual(d.digest_snapshot(before),out["snapshot_sha256"])
            self.assertEqual(["mini","ja"],out["started_arms"])
            self.assertEqual("NOT-ASSESSABLE",out["status"])
            self.assertIsNone(out["paired_comparisons"])
            self.assertEqual("NOT-ASSESSABLE",out["arm_diagnostics"]["ja"]["status"])
            self.assertEqual("NOT-ASSESSABLE",out["arm_diagnostics"]["en"]["status"])
            mini=out["arm_diagnostics"]["mini"]
            self.assertEqual(95/96,mini["primary_exact_recovery_rate"])
            self.assertEqual({"MATCH":95,"MISMATCH":0,"NOT-ASSESSABLE":1,"assessable":95},mini["clause_diagnostics"]["p1"]["negated"])
            self.assertEqual(hashlib.sha256((results/"mini-report.json").read_bytes()).hexdigest(),mini["report_sha256"])
            for name in ("ja-report.json","en-started.json","en-report.json"):
                shutil.copyfile(self.results/name,results/name)
            out=d.run(bundle,self.ref)
            self.assertEqual("COMPUTED",out["status"])
            self.assertEqual(self.fixture["summary"]["paired_comparisons"],out["paired_comparisons"])
            self.assertEqual(94/96,out["arm_diagnostics"]["ja"]["primary_exact_recovery_rate"])
            self.assertEqual({"MATCH":94,"MISMATCH":2,"NOT-ASSESSABLE":0,"assessable":96},out["arm_diagnostics"]["ja"]["clause_diagnostics"]["p1"]["negated"])

    def test_wrong_identity_and_modified_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle,results=self.copy_study(Path(tmp))
            with self.assertRaisesRegex(ValueError,"unexpected study digest"):
                d.run(bundle,self.ref)
            with patch.object(d,"STUDY_PIN",self.fixture["pin"]):
                with self.assertRaisesRegex(ValueError,"wrong reference revision"):
                    d.run(bundle,Path(__file__).resolve().parents[2])
                with patch.object(d,"SOURCE_PIN","0"*64),self.assertRaisesRegex(ValueError,"unexpected study identity"):
                    d.run(bundle,self.ref)
                p=results/"mini-report.json"
                obj=json.loads(p.read_bytes())
                obj["rows"][1]["decoded_cmr"]["propositions"][0]["negated"]=42
                p.write_text(json.dumps(obj))
                with self.assertRaises(subprocess.CalledProcessError):
                    d.run(bundle,self.ref)

    def test_snapshot_isolation_and_mutation_rejection(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(d,"STUDY_PIN",self.fixture["pin"]):
            bundle,results=self.copy_study(Path(tmp))
            raw=(results/"mini-report.json").read_bytes()
            real=subprocess.run
            def change_live(*args,**kwargs):
                command=args[0]
                if "-I" in command:
                    # Simulate replacement of live report after stable capture.
                    (results/"mini-report.json").write_bytes(b"invalid replacement")
                return real(*args,**kwargs)
            with patch.object(d.subprocess,"run",side_effect=change_live):
                out=d.run(bundle,self.ref)
            self.assertEqual(hashlib.sha256(raw).hexdigest(),out["arm_diagnostics"]["mini"]["report_sha256"])
            self.assertEqual(95/96,out["arm_diagnostics"]["mini"]["primary_exact_recovery_rate"])
            (results/"mini-report.json").write_bytes(raw)
            def change_snapshot(*args,**kwargs):
                command=args[0]
                result=real(*args,**kwargs)
                if "-I" in command:
                    snapshot=Path(command[-2])
                    (snapshot.with_name(snapshot.name+".results")/"mini-report.json").write_bytes(b"changed snapshot")
                return result
            with patch.object(d.subprocess,"run",side_effect=change_snapshot):
                with self.assertRaisesRegex(ValueError,"snapshot changed during verification"):
                    d.run(bundle,self.ref)
            self.assertEqual(raw,(results/"mini-report.json").read_bytes())


if __name__=="__main__":
    unittest.main()
