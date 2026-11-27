"""Audit both frozen PAIR-COMP archives with pinned, offline replay only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from audit_openrouter_20261127 import clean_environment, digest, require

REFERENCE = "1d1a5a48e78dc9f6706a63a077ae8a10df72ae1b"
DIAGNOSTICS = "c657576343246021136fc948c09db28b828326c6"
SOURCE = "b7310672dc5c73bfc4f486daf9db5b07f25ca021047d2db177702d4ad8b840e9"
PARENT_PIN = "d59ec8408615b5f0e90a625ec5ff29054a01a5e4af344438b3b8dae3921ba543"
SUPPLEMENT_PIN = "c2e912b51ddb55b4e17ee0129a8347c9c9caff4b98dce8db34658e22bf40d4cd"
PARENT = "openrouter-composition-20261127"
SUPPLEMENT = "openrouter-composition-en-supplement-001"
PARENT_BUNDLE = "or-comp-pilot-001"
SUPPLEMENT_BUNDLE = "or-comp-en-supplement-001"
SNAPSHOT = "fddd7933ded700a43a47882a77552efca1e8cc2512fa1d7e54dad55d15cb3605"
CONTRACTS = {
    PARENT: ("a548da6e18b48be189590ac558a1642e28313623a8c7e4decd12c9dbcee90f1f", 25, 1155526,
             "sfm-avle-composition-empirical-archive/v1"),
    SUPPLEMENT: ("27986abfb7e7cc034c66ebefba982ff141e61b7d27f90bc538449b717c0bccac", 17, 291296,
                 "sfm-avle-composition-en-supplement-archive/v1"),
}


def verify_checkout(path, commit):
    require(path.is_dir() and not path.is_symlink(), "checkout directory required")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(path), *args],
                                       env=clean_environment(), text=True).strip()
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == path,
            "checkout must be repository root")
    require(git("rev-parse", "HEAD") == commit, "wrong reference revision")
    require(not git("status", "--porcelain", "--untracked-files=all"), "reference checkout not clean")


def capture_archive(root, kind):
    """Capture exact indexed bytes; README is explanatory and unpinned."""
    expected_pin, count, size, schema = CONTRACTS[kind]
    require(root.is_dir() and not root.is_symlink(), "archive directory required")
    index_path = root / "archive-index.json"
    require(index_path.is_file() and not index_path.is_symlink(), "index must be regular file")
    raw = index_path.read_bytes()
    require(digest(raw) == expected_pin, "archive index digest mismatch")
    index = json.loads(raw)
    require(index["schema"] == schema and index["reference_commit"] == REFERENCE
            and index["status"] == "NOT-ASSESSABLE" and index["evidence_role"] == "PUBLIC-DEVELOPMENT"
            and index["certification_effect"] == "NONE", "archive scope mismatch")
    if kind == PARENT:
        require(index["study_manifest_sha256"] == PARENT_PIN and index["diagnostics_commit"] == DIAGNOSTICS,
                "parent identity mismatch")
    else:
        require(index["supplement_sha256"] == SUPPLEMENT_PIN and
                index["parent_study_manifest_sha256"] == PARENT_PIN, "supplement identity mismatch")
    originals, derived = index["original_files"], index["derived_files"]
    require(len(originals) == count and len(derived) == 1 and not originals.keys() & derived.keys(),
            "archive census mismatch")
    hashes = originals | derived
    expected = set(hashes) | {"archive-index.json", "README.md"}
    directories = {p.as_posix() for name in expected for p in Path(name).parents if p != Path(".")}
    actual, actual_dirs = set(), set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "archive symlink")
        name = path.relative_to(root).as_posix()
        if path.is_file():
            actual.add(name)
        else:
            require(path.is_dir(), "unsupported archive entry")
            actual_dirs.add(name)
    require(actual == expected and actual_dirs == directories, "archive file set mismatch")
    captured = {"archive-index.json": raw, "README.md": (root/"README.md").read_bytes()}
    for name, expected_hash in hashes.items():
        p = root/name
        require(p.is_file() and not p.is_symlink(), "nonregular archive file")
        data = p.read_bytes()
        require(digest(data) == expected_hash, "archive digest mismatch: "+name)
        captured[name] = data
    require(sum(len(captured[k]) for k in originals) == size, "archive byte census mismatch")
    return captured


def materialize(path, captured):
    path.mkdir()
    for name, raw in captured.items():
        p = path/name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as out:
            out.write(raw)


PARENT_CHILD = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from sfm_avle_ref.openrouter_study import summarize
print(json.dumps(summarize(Path(sys.argv[2]),sys.argv[3]),allow_nan=False))
"""

# Never call prepare or run in archived code. Use a fixed argument vector.
SUPPLEMENT_CHILD = """
import runpy, sys
sys.path.insert(0,sys.argv[1])
runner,bundle,pin=sys.argv[2:]
sys.argv=[runner,"summarize","--bundle",bundle,"--pin",pin]
runpy.run_path(runner,run_name="__main__")
"""


def child(args, reference, expected_exit):
    p = subprocess.run([sys.executable,"-I","-B",*args], cwd=reference,
                       env=clean_environment(), capture_output=True,text=True)
    require(p.returncode == expected_exit, "offline replay exit mismatch")
    return p.stdout


def check_parent(root, captured, ref, diag):
    bundle=root/PARENT_BUNDLE
    summary=json.loads(child(["-c",PARENT_CHILD,str(ref/"reference"),str(bundle),PARENT_PIN],ref,0))
    require(summary == json.loads(captured[PARENT_BUNDLE+"-summary.json"]), "parent summary mismatch")
    require(summary["status"]=="NOT-ASSESSABLE" and summary["paired_comparisons"] is None and
            summary["study"]["prepared_reference_source_sha256"]==SOURCE and
            summary["started_arms"]==["mini","ja","en"] and not summary["not_started_arms"] and
            summary["attempted_items"]=={"mini":96,"ja":96,"en":28} and
            summary["arm_rates"]=={"mini":.96875,"ja":1.0,"en":None}, "parent outcomes mismatch")
    result=json.loads(child([str(diag/"validation/empirical/diagnose_comp_pilot.py"),
                             "--bundle",str(bundle),"--reference-checkout",str(ref)],ref,0))
    require(result==json.loads(captured[PARENT_BUNDLE+"-diagnostics.json"]), "diagnostic replay mismatch")
    require(result["snapshot_sha256"]==SNAPSHOT and result["status"]=="NOT-ASSESSABLE" and
            result["paired_comparisons"] is None and result["arm_diagnostics"]["en"]["status"]=="NOT-ASSESSABLE",
            "diagnostic scope mismatch")
    arms={}
    for lang,n,exact,invalid,infra,usage in (
        ("mini",96,93,3,0,(46848,57307,104155)),
        ("ja",96,96,0,0,(50160,48429,98589)),
        ("en",28,27,0,1,(13766,11824,25590))):
        report=json.loads(captured[f"{PARENT_BUNDLE}.results/{lang}-report.json"])
        rows=report["rows"]
        require(len(rows)==n and report["counts"]=={"EXACT-MATCH":exact,"INVALID-RESPONSE":invalid,
            "ADAPTER-ERROR":infra,"ABSTAIN":0,"NONMATCH":0,"TIMEOUT":0}, "parent arm counts mismatch")
        u=[r["adapter_diagnostic"]["usage"] for r in rows if r["adapter_diagnostic"]["usage"] is not None]
        require(len(u)==n-infra and all(x["cost"]==0 for x in u) and
            tuple(sum(x[k] for x in u) for k in ("prompt_tokens","completion_tokens","total_tokens"))==usage,
            "parent usage mismatch")
        if lang=="en":
            require(rows[-1]["item_id"]=="pair-comp-027" and rows[-1]["adapter_diagnostic"]==
                    {"reason":"HTTP-STATUS","http_status":429,"finish_reason":None,"usage":None},
                    "parent stop mismatch")
        else:
            fields=result["arm_diagnostics"][lang]["clause_diagnostics"]
            for p in ("p1","p2"):
                for field in ("structure","predicate","agent","theme","negated","modality"):
                    require(fields[p][field]=={"MATCH":exact,"MISMATCH":0,"NOT-ASSESSABLE":invalid,
                            "assessable":exact}, "parent diagnostic count mismatch")
        if lang=="mini":
            failures=[r for r in rows if r["status"]=="INVALID-RESPONSE"]
            require([r["item_id"] for r in failures]==["pair-comp-017","pair-comp-068","pair-comp-093"]
                and all(r["stdout_bytes"]==0 and r["adapter_diagnostic"]["finish_reason"]=="length"
                    and r["adapter_diagnostic"]["reason"]=="NO-OUTPUT"
                    and r["adapter_diagnostic"]["usage"]["completion_tokens"]==1024 for r in failures),
                    "parent invalid response mismatch")
        arms[lang]={"attempted":n,"exact":exact,"invalid":invalid,"infra":infra,"usage":list(usage)}
    return {"status":"NOT-ASSESSABLE","attempted":220,"arms":arms,"paired_comparisons":None}


def check_supplement(root,captured,ref):
    bundle=root/SUPPLEMENT_BUNDLE
    stdout=child(["-c",SUPPLEMENT_CHILD,str(ref/"reference"),str(root/"en-supplement-runner.py"),
                  str(bundle),SUPPLEMENT_PIN],ref,2)
    require(stdout.startswith("SUMMARY "), "supplement missing summary")
    summary=json.loads(stdout[len("SUMMARY "):])
    require(summary==json.loads(captured["summary.json"]), "supplement replay mismatch")
    require(summary["status"]=="NOT-ASSESSABLE" and summary["parent_study_status"]=="NOT-ASSESSABLE"
        and summary["attempted"]==8 and summary["n_planned"]==96 and summary["exact_recovery_rate"] is None
        and summary["paired_comparisons"] is None and summary["counts"]=={"EXACT-MATCH":7,
            "ADAPTER-ERROR":1,"ABSTAIN":0,"NONMATCH":0,"INVALID-RESPONSE":0,"TIMEOUT":0}
        and summary["api_reported_usage"]=={"prompt_tokens":3568,"completion_tokens":3122,
            "total_tokens":6690,"cost":0}, "supplement outcome mismatch")
    rows=json.loads(captured[f"{SUPPLEMENT_BUNDLE}.results/en-report.json"])["rows"]
    require(len(rows)==8 and rows[-1]["item_id"]=="pair-comp-007" and rows[-1]["adapter_diagnostic"]==
            {"reason":"HTTP-STATUS","http_status":429,"finish_reason":None,"usage":None},
            "supplement stop mismatch")
    return {"status":"NOT-ASSESSABLE","attempted":8,"exact":7,"unattempted":88,
            "paired_comparisons":None}


def audit(parent,supplement,ref,diag):
    roots=[parent,supplement,ref,diag]
    require(all(not p.is_symlink() for p in roots), "symlink root")
    parent,supplement,ref,diag=(p.resolve() for p in roots)
    roots=[parent,supplement,ref,diag]
    require(all(not a.is_relative_to(b) for i,a in enumerate(roots)
                for j,b in enumerate(roots) if i!=j), "archives and checkouts must be separate")
    verify_checkout(ref,REFERENCE)
    verify_checkout(diag,DIAGNOSTICS)
    captures={PARENT:capture_archive(parent,PARENT),SUPPLEMENT:capture_archive(supplement,SUPPLEMENT)}
    # The original inputs shared by both studies must match exactly.
    for name in ("benchmark.json","config.json","model-evidence","manifest.json","en-surfaces.json","en-specification.txt"):
        require(captures[PARENT][PARENT_BUNDLE+"/"+name]==
                captures[SUPPLEMENT][SUPPLEMENT_BUNDLE+"/"+name], "cross-study frozen input mismatch")
    with tempfile.TemporaryDirectory(prefix="sfm-composition-audit-") as tmp:
        base=Path(tmp)
        for kind,captured in captures.items():
            materialize(base/kind,captured)
            require(capture_archive(base/kind,kind)==captured,"snapshot materialization mismatch")
        results={PARENT:check_parent(base/PARENT,captures[PARENT],ref,diag),
                 SUPPLEMENT:check_supplement(base/SUPPLEMENT,captures[SUPPLEMENT],ref)}
        for kind,captured in captures.items():
            require(capture_archive(base/kind,kind)==captured,"snapshot changed during audit")
    require(capture_archive(parent,PARENT)==captures[PARENT] and
            capture_archive(supplement,SUPPLEMENT)==captures[SUPPLEMENT],"live archive changed during audit")
    verify_checkout(ref,REFERENCE)
    verify_checkout(diag,DIAGNOSTICS)
    return {"status":"PASS","reference_commit":REFERENCE,"diagnostics_commit":DIAGNOSTICS,
            "original_files":42,"original_bytes":1446822,"derived_files":2,
            "attempted_observations":228,"studies":results,"evidence_role":"PUBLIC-DEVELOPMENT",
            "certification_effect":"NONE","scope":"Offline replay only; no inference or independent model replication."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent",type=Path,required=True)
    p.add_argument("--supplement",type=Path,required=True)
    p.add_argument("--reference-checkout",type=Path,required=True)
    p.add_argument("--diagnostics-checkout",type=Path,required=True)
    a=p.parse_args()
    try:
        out=audit(a.parent,a.supplement,a.reference_checkout,a.diagnostics_checkout)
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print("COMPOSITION ARCHIVE AUDIT FAILED: "+str(exc),file=sys.stderr)
        return 2
    print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
