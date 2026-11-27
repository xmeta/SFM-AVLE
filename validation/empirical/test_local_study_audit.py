"""Generate synthetic 96-item arms with the original runner, then audit offline."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import audit_local_study as a
from test_archive_audit import reject

FIXTURE = """
import json,subprocess,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,sys.argv[1])
from sfm_avle_ref import paired_study as paired, decoder_trial as trial, local_decoder as local
root=Path(sys.argv[2])
cfg={"schema":"sfm-avle-local-chat-config/v1","host":"127.0.0.1","port":1,
     "model_family":"fixture","model_id":"fixture","model_revision":"fixture",
     "temperature":0,"max_tokens":128,"http_timeout_seconds":2}
files=paired.prepare_files(local.json_bytes(cfg),b"synthetic",
    study_id="fixture",preregistration_id="fixture",execution_kind="SYNTHETIC-CONFORMANCE",
    timeout_seconds=5,order=["en","mini","ja"],corpus_id="PAIR-COMP/1.0.0")
bundle=root/"bundle"
paired.write_bundle(bundle,files)
pin=trial.digest(files[paired.MANIFEST])
gold={x["id"]:x["cmr"] for x in json.loads(files["benchmark.json"])["items"]}
requests={}
for lang in ("en","mini","ja"):
    spec=files[lang+"-specification.txt"].decode()
    for row in json.loads(files[lang+"-surfaces.json"])["items"]:
        req=local.canonical_json(trial.request_for(row["surface"],spec))
        requests[req]=(lang,gold[row["item_id"]])
identity=trial.execution_identity()
calls=[]
def fake(argv,*,input,**kwargs):
    lang,g=requests[input.decode().strip()]
    calls.append(lang)
    if sys.argv[3]=="failure" and lang=="mini" and calls.count("mini")==1:
        return subprocess.CompletedProcess(argv,2,b"",b"")
    if lang=="mini" and calls.count("mini")>48:
        g=json.loads(json.dumps(g))
        g["propositions"][0]["negated"]=not g["propositions"][0]["negated"]
    payload=local.json_bytes({"status":"ok","cmr":g})
    return subprocess.CompletedProcess(argv,0,payload,b"")
with patch.object(trial,"execution_identity",return_value=identity),patch.object(trial.subprocess,"run",side_effect=fake):
    s=paired.run_study(bundle,pin,root/"results")
assert len(calls)==(192 if sys.argv[3]=="failure" else 288)
assert s["status"]==("NOT-ASSESSABLE" if sys.argv[3]=="failure" else "COMPUTED")
print(pin)
"""


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--reference-checkout",type=Path,required=True)
    args=p.parse_args()
    ref=args.reference_checkout.resolve()
    a.verify_checkout(ref,a.REFERENCE)
    for mode in ("complete","failure"):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            proc=subprocess.run([sys.executable,"-I","-B","-c",FIXTURE,
                str(ref/"reference"),str(root),mode],cwd=ref,
                env=a.clean_environment(),capture_output=True,text=True,check=True)
            pin=proc.stdout.strip()
            b,o=root/"bundle",root/"results"
            result=a.audit(b,o,ref,pin)
            assert result["status"]==("COMPUTED" if mode=="complete" else "NOT-ASSESSABLE")
            assert len(result["verified_arms"])==(3 if mode=="complete" else 2)
            assert (result["paired_comparisons"] is None)==(mode=="failure")
            if mode=="complete":
                assert len(result["paired_comparisons"])==3
                assert [p["counts"]["both_match"] for p in result["paired_comparisons"]]==[96,48,48]
                assert result["paired_comparisons"][1]["counts"]=={"both_match":48,"a_only":48,"b_only":0,"neither_match":0}
                assert result["paired_comparisons"][1]["exact_recovery_difference_a_minus_b"]==.5
            summary=o/"study-report.json"
            original=summary.read_bytes()
            summary.unlink()
            partial=a.audit(b,o,ref,pin)
            assert partial["status"]=="NO-FINAL-REPORT" and partial["paired_comparisons"] is None
            summary.write_bytes(original)
            changed=json.loads(original)
            changed["arm_rates"]["en"]=0.25
            summary.write_text(json.dumps(changed))
            reject(lambda:a.audit(b,o,ref,pin),"summary rates mismatch")
            summary.write_bytes(original)
            report=o/"en-report.json"
            raw=report.read_bytes()
            altered=json.loads(raw)
            altered["rows"][0]["stdout_sha256"]="0"*64
            report.write_text(json.dumps(altered))
            reject(lambda:a.audit(b,o,ref,pin),"stdout digest or length mismatch")
            report.write_bytes(raw)
            reject(lambda:a.audit(b,o,ref,"0"*64),"external study pin mismatch")
            extra=o/"extra.json"
            extra.write_bytes(b"{}")
            reject(lambda:a.audit(b,o,ref,pin),"unexpected result file")
            extra.unlink()
            extra.symlink_to(report)
            reject(lambda:a.audit(b,o,ref,pin),"nonregular evidence entry")
            extra.unlink()
            if mode=="failure":
                for final_present in (True,False):
                    if final_present:
                        summary.write_bytes(original)
                    else:
                        summary.unlink()
                    bad=o/"ja-unverified-report.json"
                    bad.write_bytes(b"{}")
                    reject(lambda:a.audit(b,o,ref,pin),"unverified arm after infrastructure failure")
                    bad.unlink()
                    # A correctly bound ja report would require separate original observations.
                    # Copying en under ja is also rejected by original provenance checks.
                    bad=o/"ja-report.json"
                    bad.write_bytes(raw)
                    reject(lambda:a.audit(b,o,ref,pin),"arm report provenance mismatch")
                    bad.unlink()
                summary.write_bytes(original)
            else:
                changed=json.loads(original)
                changed["paired_comparisons"][1]["counts"]["both_match"]=49
                summary.write_text(json.dumps(changed))
                reject(lambda:a.audit(b,o,ref,pin),"summary outcome mismatch")
                summary.write_bytes(original)
                # Valid prefix + unverified next arm on an execution exception.
                (o/"ja-report.json").unlink()
                (o/"mini-report.json").unlink()
                bad=o/"mini-unverified-report.json"
                bad.write_bytes(b"{}")
                summary.unlink()
                partial=a.audit(b,o,ref,pin)
                assert partial["status"]=="NO-FINAL-REPORT" and partial["paired_comparisons"] is None
                assert partial["unverified_report_sha256"]=={"mini":a.digest(b"{}")}
                failed=json.loads(original)
                failed.update(status="NOT-ASSESSABLE",started_arms=["en","mini"],not_started_arms=["ja"],
                    failure={"arm":"mini","reason":"ARM-EXECUTION-OR-EVIDENCE-ERROR"},
                    paired_comparisons=None,arm_rates={"en":1.0,"mini":None,"ja":None},
                    arm_report_sha256={"en":failed["arm_report_sha256"]["en"]},
                    observation_retention_counts={"en":failed["observation_retention_counts"]["en"]},
                    unverified_arm_report_sha256={"mini":a.digest(b"{}")})
                summary.write_text(json.dumps(failed))
                checked=a.audit(b,o,ref,pin)
                assert checked["status"]=="NOT-ASSESSABLE" and checked["paired_comparisons"] is None
            print("PASS",mode,flush=True)
    print("Local study offline replay tests passed")


if __name__=="__main__":
    main()
