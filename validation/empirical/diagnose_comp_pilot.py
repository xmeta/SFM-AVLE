"""Read-only, exploratory diagnostics for the preregistered PAIR-COMP pilot.

Primary exact recovery remains unchanged. Analyze only verified complete arms.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

REFERENCE = "1d1a5a48e78dc9f6706a63a077ae8a10df72ae1b"
SOURCE_PIN = "b7310672dc5c73bfc4f486daf9db5b07f25ca021047d2db177702d4ad8b840e9"
STUDY_PIN = "d59ec8408615b5f0e90a625ec5ff29054a01a5e4af344438b3b8dae3921ba543"
N = 96
LANGS = ("mini", "ja", "en")
FIELDS = ("predicate", "agent", "theme", "negated", "modality")
STATES = ("MATCH", "MISMATCH", "NOT-ASSESSABLE")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exact(a, b):
    # JSON equality must not confuse false/0 or true/1.
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def field_paths(gold, actual, path, missing, extra):
    """Report missing/extra object keys, not inferred semantic errors."""
    if not isinstance(gold, dict) or not isinstance(actual, dict):
        return
    missing.extend(path + "." + k for k in sorted(gold.keys() - actual.keys()))
    # Unknown keys may be arbitrary model output. Record count, not their text.
    extra.extend(path + ".<extra-key>" for _ in actual.keys() - gold.keys())


def indexed_ids(items):
    out = {}
    if not isinstance(items, list):
        return out
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            out.setdefault(item["id"], []).append(item)
    return out


def diagnose_row(row):
    gold, actual = row["gold"], row["decoded_cmr"]
    result = {"item_id": row["item_id"], "primary_status": row["status"],
              "clauses": {}, "missing_fields": [], "extra_fields": [],
              "missing_propositions": 0, "extra_propositions": None,
              "duplicate_proposition_ids": None, "duplicate_entity_ids": None,
              "missing_entities": None, "extra_entities": None}
    g = indexed_ids(gold["propositions"])
    require(set(g) == {"p1", "p2"} and all(len(v) == 1 for v in g.values()), "unexpected gold clauses")
    if row["status"] in ("INVALID-RESPONSE", "ABSTAIN"):
        require(actual is None, "unexpected decoded output")
        result["missing_propositions"] = None
        result["clauses"] = {p: {"structure": "NOT-ASSESSABLE", **dict.fromkeys(FIELDS,"NOT-ASSESSABLE")} for p in ("p1","p2")}
        return result
    require(row["status"] in ("EXACT-MATCH","NONMATCH") and isinstance(actual, dict), "incomplete or invalid observation")
    missing, extra = result["missing_fields"], result["extra_fields"]
    field_paths(gold, actual, "cmr", missing, extra)
    a = indexed_ids(actual.get("propositions"))
    result["missing_propositions"] = sum(p not in a for p in g)
    result["extra_propositions"] = sum(not isinstance(x,dict) or x.get("id") not in ("p1","p2")
                                      for x in actual["propositions"])
    result["duplicate_proposition_ids"] = sum(len(v)-1 for v in a.values())
    ge, ae = indexed_ids(gold["entities"]), indexed_ids(actual.get("entities"))
    result["missing_entities"] = sum(p not in ae for p in ge)
    result["extra_entities"] = sum(not isinstance(x,dict) or x.get("id") not in ge
                                  for x in actual.get("entities", []))
    result["duplicate_entity_ids"] = sum(len(v)-1 for v in ae.values())
    for p in ge:
        if len(ae.get(p,[])) == 1:
            field_paths(ge[p][0], ae[p][0], "entity."+p, missing, extra)
    for p in ("p1","p2"):
        if len(a.get(p,[])) != 1:
            result["clauses"][p] = {"structure":"MISMATCH", **dict.fromkeys(FIELDS,"NOT-ASSESSABLE")}
            continue
        expected, observed = g[p][0], a[p][0]
        field_paths(expected, observed, p, missing, extra)
        checks = {}
        checks["predicate"] = "predicate" in observed and exact(expected["predicate"],observed["predicate"])
        checks["negated"] = type(observed.get("negated")) is bool and exact(expected["negated"],observed["negated"])
        checks["modality"] = ("modality" in expected) == ("modality" in observed) and exact(expected.get("modality"),observed.get("modality"))
        args = observed.get("arguments")
        for i, role in enumerate(("agent","theme")):
            present = isinstance(args,list) and i < len(args)
            checks[role] = present and exact(expected["arguments"][i],args[i])
            if present:
                field_paths(expected["arguments"][i],args[i],p+"."+role,missing,extra)
            else:
                missing.append(p+"."+role)
        if isinstance(args,list) and len(args)>2:
            extra.extend(p+".<extra-argument>" for _ in args[2:])
        # Unique expected ID enables field comparison. This is not a second score.
        result["clauses"][p] = {"structure":"MATCH",
                                **{k:"MATCH" if v else "MISMATCH" for k,v in checks.items()}}
    return result


def analyze_report(report):
    rows = report["rows"]
    require(report["status"] == "COMPUTED" and report["n_planned"] == N and len(rows) == N,
            "only completed 96-item arms are assessable")
    require([r["item_id"] for r in rows] == [f"pair-comp-{i:03d}" for i in range(N)],
            "unexpected item coverage")
    details = [diagnose_row(row) for row in rows]
    counts = {}
    for p in ("p1","p2"):
        counts[p] = {}
        for field in ("structure",)+FIELDS:
            c = Counter(r["clauses"][p][field] for r in details)
            counts[p][field] = {state:c[state] for state in STATES}
            counts[p][field]["assessable"] = c["MATCH"]+c["MISMATCH"]
    structure = {}
    for name in ("missing_propositions","extra_propositions","duplicate_proposition_ids",
                 "duplicate_entity_ids","missing_entities","extra_entities"):
        observed = [r[name] for r in details if r[name] is not None]
        structure[name] = {"assessable_items":len(observed),"affected_items":sum(x>0 for x in observed),
                           "occurrences":sum(observed)}
    for name in ("missing_fields","extra_fields"):
        observed = [r[name] for r in details if r["primary_status"] in ("EXACT-MATCH","NONMATCH")]
        structure[name] = {"assessable_items":len(observed),"affected_items":sum(bool(x) for x in observed),
                           "occurrences":sum(map(len,observed))}
    usage = [row["adapter_diagnostic"]["usage"] for row in rows]
    require(all(isinstance(u,dict) for u in usage),"missing usage in complete arm")
    return {"status":"COMPUTED","primary_exact_recovery_rate":report["exact_recovery_rate"],
            "primary_counts":report["counts"],"clause_diagnostics":counts,
            "structural_diagnostics":structure,
            "surface_mean_codepoints":sum(len(r["surface"]) for r in rows)/N,
            "surface_mean_utf8_bytes":sum(len(r["surface"].encode("utf-8")) for r in rows)/N,
            "api_reported_usage":{k:sum(u[k] for u in usage) for k in ("prompt_tokens","completion_tokens","total_tokens","cost")},
            "adapter_elapsed_seconds_sum":sum(r["elapsed_seconds"] for r in rows),
            "rows":details}


def clean_env():
    return {k:os.environ[k] for k in ("PATH","HOME","SYSTEMROOT","WINDIR","TMP","TEMP","TMPDIR") if k in os.environ}


def verify_reference(ref):
    def git(*args):
        return subprocess.check_output(["git","-C",str(ref),*args],text=True,env=clean_env()).strip()
    require(Path(git("rev-parse","--show-toplevel")).resolve()==ref,"wrong checkout root")
    require(git("rev-parse","HEAD")==REFERENCE,"wrong reference revision")
    require(not git("status","--porcelain","--untracked-files=all"),"reference checkout not clean")


CHILD = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from sfm_avle_ref import openrouter_study
print(json.dumps(openrouter_study.summarize(Path(sys.argv[2]),sys.argv[3]),ensure_ascii=True,allow_nan=False))
"""


def capture_directory(path, *, optional=False):
    require(not path.is_symlink(), "symlink directory")
    if optional and not path.exists():
        return None
    require(path.is_dir(), "expected evidence directory")
    files = {}
    for p in sorted(path.iterdir()):
        require(not p.is_symlink() and p.is_file(), "non-regular evidence entry")
        files[p.name] = p.read_bytes()
    return files


def capture(bundle):
    results = bundle.with_name(bundle.name+".results")
    return capture_directory(bundle), capture_directory(results, optional=True)


def materialize_snapshot(bundle, captured):
    for path, files in zip((bundle, bundle.with_name(bundle.name+".results")), captured):
        if files is None:
            continue
        path.mkdir()
        for name, raw in files.items():
            with (path/name).open("xb") as out:
                out.write(raw)


def digest_snapshot(captured):
    values = [None if files is None else
              {name:hashlib.sha256(raw).hexdigest() for name,raw in files.items()}
              for files in captured]
    return hashlib.sha256(json.dumps(values,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def run(bundle, ref):
    require(not bundle.is_symlink() and not ref.is_symlink(), "symlink root")
    bundle, ref = bundle.resolve(), ref.resolve()
    require(not bundle.is_relative_to(ref) and not ref.is_relative_to(bundle),
            "bundle and reference checkout must be separate")
    verify_reference(ref)
    captured = capture(bundle)
    # A normal arm publication during capture is not a trial failure. Reject
    # this read and let the operator rerun only the offline diagnostic.
    require(capture(bundle) == captured, "evidence changed during capture; reread offline")
    require(hashlib.sha256(captured[0]["openrouter-study.json"]).hexdigest()==STUDY_PIN,
            "unexpected study digest")
    with tempfile.TemporaryDirectory(prefix="sfm-comp-diagnostic-") as tmp:
        snapshot = Path(tmp)/bundle.name
        materialize_snapshot(snapshot,captured)
        require(capture(snapshot)==captured,"snapshot materialization mismatch")
        proc = subprocess.run([sys.executable,"-I","-B","-c",CHILD,str(ref/"reference"),str(snapshot),STUDY_PIN],
                              cwd=ref,env=clean_env(),capture_output=True,text=True,check=True)
        summary = json.loads(proc.stdout)
        require(capture(snapshot)==captured,"snapshot changed during verification")
        require(summary["study_manifest_sha256"]==STUDY_PIN and
                summary["study"]["prepared_reference_source_sha256"]==SOURCE_PIN and
                summary["study"]["corpus_id"]=="PAIR-COMP/1.0.0" and
                summary["study"]["arm_order"]==list(LANGS),"unexpected study identity")
        arms = {}
        for lang in LANGS:
            if lang not in summary["arm_report_sha256"] or summary["arm_rates"][lang] is None:
                arms[lang]={"status":"NOT-ASSESSABLE","reason":"no verified complete arm"}
                continue
            # Diagnose exactly the captured bytes the unchanged private snapshot
            # gave to the original verifier, never a subsequent live-file read.
            raw=captured[1][lang+"-report.json"]
            sha=hashlib.sha256(raw).hexdigest()
            require(sha==summary["arm_report_sha256"][lang],"report digest mismatch")
            arms[lang]=analyze_report(json.loads(raw))
            arms[lang]["report_sha256"]=sha
        require(capture(snapshot)==captured,"snapshot changed during diagnosis")
    verify_reference(ref)
    return {"study_manifest_sha256":STUDY_PIN,"reference_commit":REFERENCE,
            "snapshot_sha256":digest_snapshot(captured),
            "status":summary["status"],"started_arms":summary["started_arms"],
            "arm_diagnostics":arms,"paired_comparisons":summary["paired_comparisons"],
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
            "limitations":["Exploratory preregistered field diagnostics; no change to primary exact recovery.",
                           "Private snapshot of stable captured bytes; later arm publications are not included.",
                           "Unique proposition ID means addressable, not semantically correct.",
                           "Invalid/abstain and missing/duplicate propositions do not enter field denominators.",
                           "No independent model, gold, billing or replication evidence."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,required=True)
    p.add_argument("--reference-checkout",type=Path,required=True)
    args=p.parse_args()
    try:
        result=run(args.bundle,args.reference_checkout)
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        print("DIAGNOSTIC FAILED: "+type(exc).__name__,file=sys.stderr)
        return 2
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
