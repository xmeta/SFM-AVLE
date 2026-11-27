"""Read-only verification of local paired-study evidence using the original reference."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

from audit_composition_archives import verify_checkout
from audit_openrouter_20261127 import clean_environment, digest, require

REFERENCE = "ad4ae4f212981a6da50f84135db8ce82fd1b00ee"
ARMS = ("ja", "en", "mini")


def capture(path):
    require(path.is_dir() and not path.is_symlink(), "regular evidence directory required")
    files = {}
    for p in sorted(path.iterdir()):
        require(p.is_file() and not p.is_symlink(), "nonregular evidence entry")
        files[p.name] = p.read_bytes()
    return files


def materialize(path, files):
    path.mkdir()
    for name, raw in files.items():
        with (path/name).open("xb") as out:
            out.write(raw)


def snapshot_digest(bundle, results):
    data = [{k:digest(v) for k,v in sorted(files.items())} for files in (bundle,results)]
    return digest(json.dumps(data,sort_keys=True,separators=(",",":")).encode())


def replay(bundle, results, pin):
    # Invoked exclusively in an isolated child with the original reference.
    from sfm_avle_ref import paired_study as paired, decoder_trial as trial
    study, files = paired.verify_bundle(bundle,pin)
    protocol, _, n, _, _ = paired.corpus_contract(study["corpus_id"])
    order = study["arm_order"]
    raw = capture(results)
    reports, hashes, checks, unverified, arms = {}, {}, {}, {}, {}
    allowed = {"study-report.json"}
    for lang in order:
        name = lang+"-report.json"
        bad = lang+"-unverified-report.json"
        allowed.update((name,bad))
        require(not (name in raw and bad in raw),"conflicting reports")
        if name in raw:
            report = trial.parse_json(raw[name])
            complete, retention = paired.validate_report(report,lang,files,expected_n=n)
            reports[lang] = report
            hashes[lang] = trial.digest(raw[name])
            checks[lang] = retention
            durations=[r.get("elapsed_seconds") for r in report["rows"]]
            require(all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in durations),
                    "invalid observation duration")
            arms[lang]={"status":report["status"],"counts":report["counts"],
                "exact_recovery_rate":report["exact_recovery_rate"],"observations":len(report["rows"]),
                "elapsed_seconds_sum":sum(durations),"report_sha256":hashes[lang]}
        elif bad in raw:
            # Never score a report the original runner could not verify.
            unverified[lang]=trial.digest(raw[bad])
    require(set(raw)<=allowed,"unexpected result file")
    prefix=[lang for lang in order if lang in reports]
    require(prefix==order[:len(prefix)],"nonprefix verified arms")
    require(all(reports[lang]["status"]=="COMPUTED" for lang in prefix[:-1]),
            "verified arm after infrastructure failure")
    require(len(unverified)<=1 and (not unverified or (len(prefix)<len(order) and
            set(unverified)=={order[len(prefix)]})), "nonprefix unverified arm")
    require(not (prefix and reports[prefix[-1]]["status"]=="NOT-ASSESSABLE" and unverified),
            "unverified arm after infrastructure failure")
    if "study-report.json" not in raw:
        # A snapshot cannot distinguish a running process from an interrupted one.
        status="NO-FINAL-REPORT"
        comparisons=None
        failure=None
        summary_sha=None
    else:
        s=trial.parse_json(raw["study-report.json"])
        require(s["protocol_id"]==protocol and s["study_manifest_sha256"]==pin and
                paired.same_json(s["study"],study) and s["evidence_role"]=="PUBLIC-DEVELOPMENT"
                and s["certification_effect"]=="NONE","summary provenance mismatch")
        require(paired.same_json(s["arm_report_sha256"],hashes)
                and paired.same_json(s["unverified_arm_report_sha256"],unverified)
                and paired.same_json(s["observation_retention_counts"],checks),
                "summary report binding mismatch")
        require(paired.same_json(s["arm_rates"],
                {lang:reports[lang]["exact_recovery_rate"] if lang in reports else None for lang in ARMS}),
                "summary rates mismatch")
        failure=s["failure"]
        if len(prefix)==len(order) and all(reports[x]["status"]=="COMPUTED" for x in prefix):
            status="COMPUTED"
            started=order
            require(failure is None and not unverified,"unexpected completed failure")
            comparisons=paired.comparisons(reports,expected_n=n)
        elif prefix and reports[prefix[-1]]["status"]=="NOT-ASSESSABLE":
            status="NOT-ASSESSABLE"
            started=prefix
            require(not unverified and failure=={"arm":prefix[-1],"reason":"ARM-NOT-ASSESSABLE"},
                    "infrastructure stop mismatch")
            comparisons=None
        else:
            # The original summary may describe an exception before an arm
            # could publish a report. Its exact cause is not reconstructible.
            status="NOT-ASSESSABLE"
            require(len(prefix)<len(order),"invalid failure position")
            failed=order[len(prefix)]
            require(failure=={"arm":failed,"reason":"ARM-EXECUTION-OR-EVIDENCE-ERROR"},
                    "unverified execution stop mismatch")
            started=s["started_arms"]
            require(started in (prefix,prefix+[failed]) and
                    (not unverified or started==prefix+[failed]),"reported attempt order mismatch")
            comparisons=None
        require(s["status"]==status and paired.same_json(s["started_arms"],started)
                and paired.same_json(s["not_started_arms"],[x for x in order if x not in started])
                and paired.same_json(s["paired_comparisons"],comparisons),
                "summary outcome mismatch")
        summary_sha=trial.digest(raw["study-report.json"])
    return {"status":status,"study_manifest_sha256":pin,"protocol_id":protocol,
        "corpus_id":study["corpus_id"],"arm_order":order,"n_per_arm":n,
        "verified_arms":arms,"unverified_report_sha256":unverified,
        "study_report_sha256":summary_sha,"reported_failure":failure,
        "paired_comparisons":comparisons,"evidence_role":"PUBLIC-DEVELOPMENT",
        "certification_effect":"NONE"}


CHILD = """
import json,runpy,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
sys.path.insert(0,str(Path(sys.argv[2]).parent))
mod=runpy.run_path(sys.argv[2])
print(json.dumps(mod["replay"](Path(sys.argv[3]),Path(sys.argv[4]),sys.argv[5]),allow_nan=False))
"""


def audit(bundle,results,ref,pin):
    roots=(bundle,results,ref)
    require(all(not p.is_symlink() for p in roots),"symlink root")
    bundle,results,ref=(p.resolve() for p in roots)
    roots=(bundle,results,ref)
    require(all(not a.is_relative_to(b) for i,a in enumerate(roots)
                for j,b in enumerate(roots) if i!=j),"evidence and checkout must be separate")
    verify_checkout(ref,REFERENCE)
    inputs, outputs=capture(bundle),capture(results)
    require(capture(bundle)==inputs and capture(results)==outputs,"evidence changed during capture")
    require(digest(inputs["study-manifest.json"])==pin,"external study pin mismatch")
    with tempfile.TemporaryDirectory(prefix="sfm-local-study-audit-") as tmp:
        base=Path(tmp)
        b,o=base/"bundle",base/"results"
        materialize(b,inputs)
        materialize(o,outputs)
        require(capture(b)==inputs and capture(o)==outputs,"snapshot materialization mismatch")
        proc=subprocess.run([sys.executable,"-I","-B","-c",CHILD,str(ref/"reference"),
            str(Path(__file__).resolve()),str(b),str(o),pin],
            cwd=ref,env=clean_environment(),capture_output=True,text=True)
        require(proc.returncode==0,"original reference replay failed: "+proc.stderr[-1600:])
        value=json.loads(proc.stdout)
        require(capture(b)==inputs and capture(o)==outputs,"snapshot changed during audit")
    verify_checkout(ref,REFERENCE)
    value.update(reference_commit=REFERENCE,snapshot_sha256=snapshot_digest(inputs,outputs),
                 scope="Original evaluator replay of captured bytes only; no model calls, token usage or independent replication.")
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,required=True)
    p.add_argument("--results",type=Path,required=True)
    p.add_argument("--reference-checkout",type=Path,required=True)
    p.add_argument("--study-sha256",required=True)
    a=p.parse_args()
    try:
        out=audit(a.bundle,a.results,a.reference_checkout,a.study_sha256)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print("LOCAL STUDY AUDIT FAILED: "+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
