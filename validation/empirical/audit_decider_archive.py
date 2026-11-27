"""Pinned offline replay of the Decider pilot archive; never invokes inference."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

from audit_openrouter_20261127 import clean_environment, digest, require
from audit_composition_archives import verify_checkout, materialize

REFERENCE = "08f9a8396e5afb123ed9d379082fcf495f10b288"
SOURCE = "b010eda3a060c6a00b65d58b303d533bdc80b136d1adb44a30d6c7c6506ba163"
INDEX = "b7de23ba1c1672f245bb703c2daa987ddc5661b793d8ae8f435787ffecb8611e"
PIN = "fd419f2f23f3f112b02c41d524f2e3d3985e9f750253b2cef89225ebbc857c8c"
SNAPSHOT = "22c23941755ceb6d85060fccc37bde1dd5845488593320640a80b4cdf7197fdc"
SUMMARY = "ca67f8af75f747dc3d7b1b6119c2add2a81709485ea0aaca5f2da99144666093"
PLAN = "or-decider-choice-pilot-001-plan.json"
RESULTS = "or-decider-choice-pilot-001.results"
PROBE = "decider-neutral-probe-001"
EXPECTED = {"en": (7006, 2.6423916568473244e-6),
            "mini": (6744, 4.8832591337986227e-8),
            "ja": (7098, 4.107533397686326e-5)}


def capture(root):
    require(root.is_dir() and not root.is_symlink(), "archive directory required")
    path = root/"archive-index.json"
    require(path.is_file() and not path.is_symlink(), "regular index required")
    raw = path.read_bytes()
    require(digest(raw)==INDEX, "archive index digest mismatch")
    index=json.loads(raw)
    require(index["schema"]=="sfm-avle-decider-choice-pilot-archive/v1" and
            index["reference_commit"]==REFERENCE and index["reference_source_sha256"]==SOURCE and
            index["plan_sha256"]==PIN and index["summary_sha256"]==SUMMARY and
            index["snapshot_sha256"]==SNAPSHOT and index["evidence_role"]=="PUBLIC-DEVELOPMENT" and
            index["certification_effect"]=="NONE","archive identity mismatch")
    groups=[index[k] for k in ("original_files","supporting_probe_files","derived_files")]
    require([len(g) for g in groups]==[75,4,2],"archive census mismatch")
    hashes={k:v for group in groups for k,v in group.items()}
    require(len(hashes)==81,"overlapping archive groups")
    expected=set(hashes)|{"archive-index.json","README.md"}
    directories={p.as_posix() for name in expected for p in Path(name).parents if p!=Path(".")}
    files,dirs=set(),set()
    for p in root.rglob("*"):
        require(not p.is_symlink(),"archive symlink")
        name=p.relative_to(root).as_posix()
        if p.is_file():
            files.add(name)
        else:
            require(p.is_dir(),"unsupported archive entry")
            dirs.add(name)
    require(files==expected and dirs==directories,"archive file set mismatch")
    data={"archive-index.json":raw,"README.md":(root/"README.md").read_bytes()}
    for name,h in hashes.items():
        b=(root/name).read_bytes()
        require(digest(b)==h,"archive digest mismatch: "+name)
        data[name]=b
    require([sum(len(data[k]) for k in g) for g in groups]==[314734,1716,7656],
            "archive byte census mismatch")
    return data


CHILD="""
import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from sfm_avle_ref.choice_pilot import audit
print(json.dumps(audit(Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4])),allow_nan=False))
"""


def check_probe(data):
    request=data[PROBE+"/request.json"]
    response=data[PROBE+"/response.json"]
    marker=json.loads(data[PROBE+"/started.json"])
    obs=json.loads(data[PROBE+"/observation.json"])
    require(marker["request_sha256"]==digest(request) and
            obs["response_sha256"]==digest(response) and obs["response_bytes"]==len(response)==679 and
            obs["http_status"]==200,"neutral probe binding mismatch")
    body=json.loads(response)
    require(body["model"]=="perplexity/pplx-decider-v1.3-20261112" and body["provider"]=="Perplexity" and
            body["answers"]["color"]["choice"]=="red" and body["answers"]["shape"]["choice"]=="ball" and
            body["usage"]["cost"]==0 and body["usage"]["input_tokens"]==113 and
            body["usage"]["output_tokens"]==2 and body["usage"]["is_byok"] is False,
            "neutral probe outcome mismatch")


def diagnostics(data):
    """Reconstruct the archived descriptive statistic definition, not a new score."""
    plan=json.loads(data[PLAN])
    stats=defaultdict(list)
    per=defaultdict(lambda:defaultdict(list))
    for i,case in enumerate(plan["execution_order"]):
        obs=json.loads(data[f"{RESULTS}/{i:03d}-observation.json"])
        s=obs["score"]
        require(obs["outcome"]=="SCORED" and obs["http_status"]==200 and
                s["field_exact"] is True and s["cmr_status"]=="EXACT-MATCH" and
                s["n_correct"]==8 and s["server_reported_usage"]["cost"]==0,
                "pilot observation mismatch")
        lang=case["language"]
        probs=[]
        for q,v in s["fields"].items():
            require(v["correct"] is True and v["tie"] is False,"field outcome mismatch")
            prob=v["probabilities"][v["selected"]]
            probs.append(prob)
            per[lang][q].append((prob,v["brier"]))
        stats[lang].append((obs["elapsed_seconds"],probs))
    detail={}
    for lang,rows in sorted(stats.items()):
        probs=[x for row in rows for x in row[1]]
        detail[lang]={"items":len(rows),"fields":len(probs),
                     "mean_correct_probability":statistics.mean(probs),
                     "minimum_correct_probability":min(probs),
                     "median_request_seconds":statistics.median(r[0] for r in rows),
                     "sum_request_seconds":sum(r[0] for r in rows),
                     "per_question":{q:{"n":len(v),
                         "mean_correct_probability":statistics.mean(x[0] for x in v),
                         "mean_brier":statistics.mean(x[1] for x in v)}
                         for q,v in sorted(per[lang].items())}}
    return {"scope":"Post-hoc descriptive statistics on 12 fixed items per arm, all correct; not calibration validity, statistical inference, independent replication or certification.",
            "plan_sha256":PIN,"snapshot_sha256":SNAPSHOT,"arms":detail,
            "last_observation_completed_at":json.loads(data[f"{RESULTS}/035-observation.json"])["completed_at"],
            "all_reported_cost_zero":True,"certification_effect":"NONE"}


def audit(root,ref):
    require(not root.is_symlink() and not ref.is_symlink(),"symlink root")
    root,ref=root.resolve(),ref.resolve()
    require(not root.is_relative_to(ref) and not ref.is_relative_to(root),"archive and checkout must be separate")
    verify_checkout(ref,REFERENCE)
    data=capture(root)
    with tempfile.TemporaryDirectory(prefix="sfm-decider-audit-") as tmp:
        stage=Path(tmp)/"archive"
        materialize(stage,data)
        require(capture(stage)==data,"snapshot materialization mismatch")
        child=subprocess.run([sys.executable,"-I","-B","-c",CHILD,str(ref/"reference"),
                              str(stage/PLAN),PIN,str(stage/RESULTS)],cwd=ref,
                             env=clean_environment(),capture_output=True,text=True)
        require(child.returncode==0,"original offline replay failed")
        replay=json.loads(child.stdout)
        require(replay==json.loads(data["offline-audit.json"]),"saved audit mismatch")
        s=replay["summary"]
        require(replay["final_report_present"] is True and replay["snapshot_sha256"]==SNAPSHOT and
                s==json.loads(data[RESULTS+"/summary.json"]) and s["status"]=="COMPUTED" and
                s["attempted"]==s["scored"]==36 and s["stop"] is None and
                s["pending_attempt"] is False,"pilot summary mismatch")
        require(set(s["arms"])==set(EXPECTED),"arm coverage mismatch")
        for lang,(tokens,brier) in EXPECTED.items():
            arm=s["arms"][lang]
            require(arm=={"scored":12,"planned":12,"observed_correct_fields":96,
                         "observed_exact_items":12,"observed_tied_fields":0,
                         "observed_input_tokens":tokens,"observed_output_tokens":96,
                         "field_accuracy":1.0,"field_exact_rate":1.0,"mean_question_brier":brier},
                    "arm outcome mismatch")
        require([(r["a"],r["b"]) for r in s["paired_comparisons"]]==
                [("en","mini"),("en","ja"),("mini","ja")] and
                all(r["n"]==12 and r["counts"]=={"both_match":12,"a_only":0,"b_only":0,"neither_match":0}
                    and r["exact_difference"]==0 for r in s["paired_comparisons"]),"paired outcomes mismatch")
        check_probe(data)
        # statistics.mean is deterministic; floating summation of elapsed times
        # changed in Python 3.12. Compare these sums with explicit tight tolerance.
        actual=diagnostics(data)
        saved=json.loads(data["descriptive-diagnostics.json"])
        for lang in EXPECTED:
            a=actual["arms"][lang].pop("sum_request_seconds")
            b=saved["arms"][lang].pop("sum_request_seconds")
            require(abs(a-b)<=1e-12,"elapsed sum mismatch")
        require(actual==saved,"descriptive diagnostics mismatch")
        require(capture(stage)==data,"snapshot changed during replay")
    require(capture(root)==data,"archive changed during audit")
    verify_checkout(ref,REFERENCE)
    return {"status":"PASS","reference_commit":REFERENCE,"index_sha256":INDEX,
            "snapshot_sha256":SNAPSHOT,"original_files":75,"original_bytes":314734,
            "probe_files":4,"derived_files":2,"scored_items":36,"correct_fields":288,
            "input_tokens":20848,"output_tokens":288,"evidence_role":"PUBLIC-DEVELOPMENT",
            "certification_effect":"NONE",
            "scope":"Offline original replay and descriptive diagnostic reproduction; no inference or independent billing/model verification."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--reference-checkout",type=Path,required=True)
    args=parser.parse_args()
    try:
        value=audit(args.archive,args.reference_checkout)
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print("DECIDER ARCHIVE AUDIT FAILED: "+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(value,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
