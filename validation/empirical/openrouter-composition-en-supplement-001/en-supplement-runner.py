"""Standalone preregistered English-only supplement; no resume of prior study."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import timedelta
import tempfile
from unittest.mock import patch

from sfm_avle_ref import decoder_trial as trial, local_decoder as local
from sfm_avle_ref import openrouter_study as remote

REF="1d1a5a48e78dc9f6706a63a077ae8a10df72ae1b"
SOURCE="b7310672dc5c73bfc4f486daf9db5b07f25ca021047d2db177702d4ad8b840e9"
ORIGINAL="d59ec8408615b5f0e90a625ec5ff29054a01a5e4af344438b3b8dae3921ba543"
CONFIG="556c5d1942a00f5fcbb9ce2823b47805aa596e779e5af847b809d071c8ef3473"
EVIDENCE="b61827797c768c4688016ea1796d67581e494d47994380b5bbf215148c3897f6"
CORPUS="PAIR-COMP/1.0.0"
N=96
MANIFEST="supplement.json"
ID="or-comp-en-supplement-001"
SCRIPT=Path(__file__).resolve()

def require(ok,msg):
    if not ok: raise ValueError(msg)

def verify_ref():
    root=Path.cwd()
    require(subprocess.check_output(["git","rev-parse","--show-toplevel"],text=True).strip()==str(root),"wrong checkout")
    require(subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==REF,"wrong commit")
    require(not subprocess.check_output(["git","status","--porcelain","--untracked-files=all"],text=True).strip(),"dirty reference")
    require(trial.execution_identity()["reference_source_sha256"]==SOURCE,"wrong reference source")

def prepare_files(cfg,evidence,study_id=ID):
    require(trial.digest(cfg)==CONFIG and trial.digest(evidence)==EVIDENCE,"original config/evidence mismatch")
    files=remote.prepare_files(cfg,evidence,study_id=study_id,preregistration_id="issue-45-en-supplement-001",
        timeout_seconds=90,order=["en","ja","mini"],schedule="same-utc-day",corpus_id=CORPUS)
    del files[remote.MANIFEST]
    for lang in ("ja","mini"):
        for suffix in ("-plan.json","-adapter-manifest.json"):
            del files[lang+suffix]
    manifest={"protocol_id":"PAIR-COMP-EN-SUPPLEMENT/1.0.0","study_id":study_id,
        "parent_study_manifest_sha256":ORIGINAL,"reference_commit":REF,"reference_source_sha256":SOURCE,
        "runner_sha256":trial.digest(SCRIPT.read_bytes()),"corpus_id":CORPUS,"corpus_manifest_sha256":remote.COMP_PIN,
        "language":"en","n_planned":N,"max_requests":N,"max_requested_completion_tokens":N*1024,
        "policy":{"schedule":"same-utc-day","minimum_gap_seconds_after_response":remote.GAP_SECONDS,
            "quota_minimum":N,"quota_freshness_seconds":60,"retry":"NONE","infrastructure_failure":"STOP-IMMEDIATELY",
            "price_ceiling":remote.POLICY["price_ceiling"],"routing":"FIXED-FREE-MODEL-AND-PROVIDER-NO-FALLBACK",
            "comparison":"SUPPLEMENT-ONLY-NOT-PARENT-STUDY-COMPLETION"},
        "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
        "files":{k:trial.digest(v) for k,v in sorted(files.items())}}
    files[MANIFEST]=local.json_bytes(manifest)
    return files

def verify(bundle,pin,study_id=ID):
    require(not bundle.is_symlink(),"symlink bundle")
    files=prepare_files((bundle/"config.json").read_bytes(),(bundle/"model-evidence").read_bytes(),study_id)
    require(trial.digest(files[MANIFEST])==pin,"external supplement pin mismatch")
    require(set(p.name for p in bundle.iterdir())==set(files),"file set mismatch")
    for k,v in files.items():
        p=bundle/k
        require(not p.is_symlink() and p.is_file() and p.read_bytes()==v,"bundle bytes mismatch")
    return files

def result_dir(bundle):
    return bundle.with_name(bundle.name+".results")

def check_marker(marker,pin):
    require(marker["supplement_sha256"]==pin and marker["language"]=="en" and marker["ack_public_cloud"] is True,"marker mismatch")
    q=remote.quota_fields(marker["api_reported_free_quota"])
    requested=remote.parse_time(marker["quota_requested_at"])
    observed=remote.parse_time(marker["quota_observed_at"])
    start=remote.parse_time(marker["started_at"])
    require(q["remaining"]>=N and requested<=observed<=start and start.date()==requested.date()
        and start-requested<=timedelta(seconds=60),"quota preflight failed")
    return requested,start

def validate_report(report,files,marker_raw,pin):
    marker=trial.parse_json(marker_raw)
    _,start=check_marker(marker,pin)
    require(report["supplement_sha256"]==pin and report["attempt_marker_sha256"]==trial.digest(marker_raw),"report binding mismatch")
    remote.check_arm_window("same-utc-day",start,remote.parse_time(report["completed_at"]))
    require(not any(r.get("diagnostic_contract_failure") for r in report["rows"]),"diagnostic failure")
    remote.paired.validate_report(report,"en",files,remote_evidence=remote.evidence_for(files),allow_stopped=True,expected_n=N)
    for r in report["rows"]: remote.validate_diagnostic(r)

def execute(bundle,pin,ack=False,study_id=ID):
    remote.require_consent(ack)
    files=verify(bundle,pin,study_id)
    remote.api_key()
    out=result_dir(bundle)
    out.mkdir() # exclusive; any prior attempt blocks a new one
    marker=out/"en-started.json"
    report_path=out/"en-report.json"
    trial.preflight_report(report_path)
    requested=remote.utcnow()
    quota=remote.fetch_free_quota(remote.config_from(files["config.json"])["http_timeout_seconds"])
    observed=remote.utcnow()
    started=remote.utcnow()
    mark={"supplement_sha256":pin,"language":"en","ack_public_cloud":True,
        "api_reported_free_quota":quota,"quota_requested_at":requested.isoformat(),
        "quota_observed_at":observed.isoformat(),"started_at":started.isoformat()}
    check_marker(mark,pin)
    trial.publish_report(marker,mark)
    raw=marker.read_bytes()
    argv=[sys.executable,"-m","sfm_avle_ref.openrouter_study","adapter","--config",str((bundle/"config.json").resolve()),
        "--config-sha256",CONFIG,"--language","en","--ack-public-cloud","--corpus-id",CORPUS,
        "--quota-requested-at",requested.isoformat(),"--arm-started-at",started.isoformat()]
    report=trial.run(files["en-plan.json"],files["benchmark.json"],files["en-surfaces.json"],files["en-specification.txt"],argv,
        manifest_raw=files["en-adapter-manifest.json"],diagnostics_parser=remote.parse_diagnostic,
        expected_reference_sha256=SOURCE,stop_on_infrastructure_error=True,minimum_gap_seconds=remote.GAP_SECONDS,
        diagnostic_validator=remote.validate_diagnostic)
    report.update(openrouter_adapter_evidence=remote.evidence_for(files),supplement_sha256=pin,
                  attempt_marker_sha256=trial.digest(raw),completed_at=remote.utcnow().isoformat())
    try:
        require(verify(bundle,pin,study_id)==files and marker.read_bytes()==raw,"input changed")
        validate_report(report,files,raw,pin)
    except Exception:
        trial.publish_report(out/"en-unverified-report.json",report)
        raise
    trial.publish_report(report_path,report)
    return report

def summarize(bundle,pin,study_id=ID):
    files=verify(bundle,pin,study_id)
    out=result_dir(bundle)
    raw=(out/"en-started.json").read_bytes()
    report_raw=(out/"en-report.json").read_bytes()
    report=trial.parse_json(report_raw)
    validate_report(report,files,raw,pin)
    rows=report["rows"]
    usages=[r["adapter_diagnostic"]["usage"] for r in rows if r["adapter_diagnostic"]["usage"] is not None]
    return {"supplement_sha256":pin,"parent_study_manifest_sha256":ORIGINAL,
        "status":report["status"],"n_planned":N,"attempted":len(rows),"exact_recovery_rate":report["exact_recovery_rate"],
        "counts":report["counts"],"report_sha256":trial.digest(report_raw),"marker_sha256":trial.digest(raw),
        "api_reported_usage":{k:sum(u[k] for u in usages) for k in ("prompt_tokens","completion_tokens","total_tokens","cost")},
        "elapsed_seconds_sum":sum(r["elapsed_seconds"] for r in rows),
        "parent_study_status":"NOT-ASSESSABLE","paired_comparisons":None,
        "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE"}

def selftest(cfg,evidence):
    # Existing reference runner and judge, synthetic child responses only.
    identity=trial.execution_identity()
    for mode in ("complete","429","low-quota"):
        with tempfile.TemporaryDirectory() as d:
            bundle=Path(d)/"fixture"
            files=prepare_files(cfg,evidence,"synthetic-en-fixture")
            remote.paired.write_bundle(bundle,files)
            pin=trial.digest(files[MANIFEST])
            golds={i["id"]:i["cmr"] for i in json.loads(files["benchmark.json"])["items"]}
            expected={r["surface"]:golds[r["item_id"]] for r in json.loads(files["en-surfaces.json"])["items"]}
            calls=[]
            def fake(argv,*,input,**kwargs):
                req=json.loads(input)
                calls.append(req)
                if mode=="429" and len(calls)==2:
                    info={"reason":"HTTP-STATUS","finish_reason":None,"http_status":429,"usage":None}
                    return subprocess.CompletedProcess(argv,2,b"",remote.PREFIX+local.json_bytes(info))
                info={"reason":"CONTENT","finish_reason":"stop","http_status":200,"usage":{"prompt_tokens":12,"completion_tokens":2,"total_tokens":14,"cost":0}}
                return subprocess.CompletedProcess(argv,0,local.json_bytes({"status":"ok","cmr":expected[req["surface"]]}),remote.PREFIX+local.json_bytes(info))
            remaining=95 if mode=="low-quota" else 100
            with patch.dict(os.environ,{"OPENROUTER_API_KEY":"fixture-only"}),patch.object(trial,"execution_identity",return_value=identity),patch.object(trial.subprocess,"run",side_effect=fake),patch.object(trial.time,"sleep"),patch.object(remote,"fetch_free_quota",return_value={"limit":1000,"used":1000-remaining,"remaining":remaining}):
                if mode=="low-quota":
                    try: execute(bundle,pin,True,"synthetic-en-fixture")
                    except ValueError: pass
                    else: raise AssertionError("low quota accepted")
                    require(not calls,"calls on low quota")
                else:
                    r=execute(bundle,pin,True,"synthetic-en-fixture")
                    require(len(calls)==(96 if mode=="complete" else 2),"wrong request count")
                    require(r["status"]==("COMPUTED" if mode=="complete" else "NOT-ASSESSABLE"),"unexpected status")
                    require(summarize(bundle,pin,"synthetic-en-fixture")["attempted"]==len(calls),"replay mismatch")
                    try: execute(bundle,pin,True,"synthetic-en-fixture")
                    except FileExistsError: pass
                    else: raise AssertionError("retry accepted")
            print("SELFTEST",mode,"PASS",flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["prepare","run","summarize"])
    p.add_argument("--bundle",type=Path,required=True)
    p.add_argument("--original",type=Path)
    p.add_argument("--pin")
    p.add_argument("--ack-public-cloud",action="store_true")
    a=p.parse_args()
    verify_ref()
    if a.command=="prepare":
        original=a.original.resolve()
        require(trial.digest((original/remote.MANIFEST).read_bytes())==ORIGINAL,"parent manifest mismatch")
        cfg,evidence=(original/"config.json").read_bytes(),(original/"model-evidence").read_bytes()
        selftest(cfg,evidence)
        files=prepare_files(cfg,evidence)
        remote.paired.write_bundle(a.bundle,files)
        pin=trial.digest(files[MANIFEST])
        verify(a.bundle,pin)
        print("PIN",pin,flush=True)
        print("MANIFEST",files[MANIFEST].decode(),flush=True)
        return 0
    require(a.pin is not None,"pin required")
    if a.command=="run":
        report=execute(a.bundle.resolve(),a.pin,a.ack_public_cloud)
        print("REPORT",report["status"],len(report["rows"]),flush=True)
    summary=summarize(a.bundle.resolve(),a.pin)
    print("SUMMARY",json.dumps(summary,sort_keys=True),flush=True)
    return 0 if summary["status"]=="COMPUTED" else 2

if __name__=="__main__":
    try: sys.exit(main())
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:
        print("SUPPLEMENT STOPPED",type(e).__name__,flush=True)
        sys.exit(2)
