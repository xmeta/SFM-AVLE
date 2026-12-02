"""Independent validation of saved LVL evidence. Hashes are not authentication."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from research.lojban_tavi import lvl_scope_bridge as bridge
from research.lojban_tavi import scope_compare
from research.tavi import scope, scope_audit
from sfm_avle_ref import paired_scope

PIN = "885237fefac1e196102f172e07fdc82b40c73da8"
HERE = bridge.HERE


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(raw):
    return sha256(raw).hexdigest()


def strict_json(raw):
    def pairs(items):
        obj = {}
        for k,v in items:
            require(k not in obj, "duplicate JSON key")
            obj[k] = v
        return obj
    def nonfinite(token):
        raise ValueError("nonfinite JSON constant: " + token)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=nonfinite)


def exact(value, expected, detail):
    # Python == would accept bool/int and float/int equality.
    require(bridge.encoded(value)==bridge.encoded(expected),detail)


def raw_file(path):
    require(path.is_file() and not path.is_symlink(), "expected regular file: "+path.name)
    return path.read_bytes()


def inventory(folder, names):
    require(folder.is_dir() and not folder.is_symlink(), "expected directory")
    require({p.name for p in folder.iterdir()}==set(names), "unexpected directory inventory: "+folder.name)


def hash_file(path, expected):
    require(bridge.hex_id(expected), "invalid file digest")
    raw = raw_file(path)
    require(digest(raw)==expected, "file digest mismatch: "+path.name)
    return raw


def expected_cells(playground):
    parent_raw = (HERE/"lvl_scope_contract.json").read_bytes()
    require(scope_compare.blob(parent_raw)==bridge.PIN,"scope contract changed")
    parent = strict_json(parent_raw)
    for path,pin in parent["parents"].items():
        require(scope_compare.blob((bridge.ROOT/path).read_bytes())==pin,"parent changed")
    lc = strict_json((HERE/"scope_contract.json").read_bytes())
    tc = strict_json((bridge.ROOT/"research/tavi/scope_contract.json").read_bytes())
    rows = paired_scope.build()["items"]
    axes = [paired_scope.axes(r["ast"]) for r in rows]
    lmsgs = [scope_compare.surface(lc,p,d,s,n,tuple(lc["census"]["canonical_lojban"]))
             for p,d,s,n in axes]
    tmsgs = [scope_audit.registered_surface(tc,"assert",p,d,s,n,tuple(lc["census"]["canonical_tavi"]))
             for p,d,s,n in axes]
    require(len(rows)==len(set(lmsgs))==len(set(tmsgs))==16,"source population")
    proc = subprocess.run(["node",str(HERE/"parse_scope.mjs"),str(HERE/"scope_contract.json"),str(playground)],
                          input=json.dumps(lmsgs),text=True,capture_output=True,check=True,timeout=120)
    decoded = strict_json(proc.stdout)
    require(isinstance(decoded,list) and len(decoded)==16,"parser response count")
    for row,(p,d,s,n),lm,tm,ir in zip(rows,axes,lmsgs,tmsgs,decoded,strict=True):
        expected = ("assert",p,d,s,n)
        require(ir["status"]=="OK","Lojban source rejected")
        la = tuple(ir[k] for k in ("act","predicate","direction","scope","negated"))
        require(type(la[-1]) is bool and la==scope.decode(tm)==expected,"surface axes mismatch")
        for mask,gold in enumerate(row["world_truth"]):
            require(type(gold) is bool and gold==scope_audit.oracle(s,n,mask),"gold mismatch")
            w = bridge.world(p,d,mask)
            doc = bridge.lower(la,bridge.DOMAINS,w)
            require(bridge.encoded(doc)==bridge.encoded(bridge.lower(scope.decode(tm),bridge.DOMAINS,w)),
                    "candidate target mismatch")
            require(bridge.local_fixed_point(doc)==gold,"local Horn mismatch")
            native = {(q,a,b):v for (q,e,a,b),v in w.items()}
            require(scope.interpret(tm,{"A":bridge.DOMAINS["x"],"B":bridge.DOMAINS["y"]},native)
                    ==("assert",gold),"Tavi runtime mismatch")
            yield {"predicate":p,"direction":d,"scope":s,"negated":n,"mask":mask,
                   "tavi_surface":tm,"lojban_surface":lm},doc,gold


def validate_payload(root, report, playground, *, published=True, binary=None, binary_hash=None):
    root = Path(root)
    require(type(report) is dict,"manifest must be object")
    raw = (HERE/"lvl_bundle_contract.json").read_bytes()
    require(scope_compare.blob(raw)==PIN,"bundle contract changed")
    c = strict_json(raw)
    evidence_raw = (HERE/"lvl_evidence_contract.json").read_bytes()
    require(scope_compare.blob(evidence_raw)==c["parent"]["blob"]==bridge.EVIDENCE_PIN,"evidence contract changed")
    ec = strict_json(evidence_raw)
    parent_raw = (HERE/"lvl_scope_contract.json").read_bytes()
    require(scope_compare.blob(parent_raw)==bridge.PIN,"scope contract changed")
    mode = report.get("lvl_status")
    require(mode in ("VERIFIED-COMPLETE","REFERENCE-UNVERIFIED"),"unsupported bundle status")
    closure = mode=="VERIFIED-COMPLETE"
    lv = report.get("lvl_executable_sha256")
    nm = report.get("nemo_executable_sha256")
    require(bridge.hex_id(lv) and (bridge.hex_id(nm) if closure else nm is None),"bad binary hashes")
    require(bool(binary)==bool(binary_hash),"approved binary and digest must be paired")
    if binary:
        require(closure,"proof replay requires closure bundle")
        require(binary_hash==lv,"replay binary differs from recorded binary")
        binary = bridge.checked_binary(binary,binary_hash)
    dirs = [f"cell-{i:03d}" for i in range(256)]
    inventory(root,["context.json"]+dirs+(["manifest.json"] if published else []))
    ctx_raw = hash_file(root/"context.json",report.get("evidence_context_sha256"))
    ctx = strict_json(ctx_raw)
    exact(ctx,{"protocol":ec["id"],"contract_sha256":digest(evidence_raw),
               "parent_contract_sha256":digest(parent_raw),
               "lvl_expected_source_commit":ec["lvl"]["commit"],
               "lvl_executable_sha256":lv,"nemo_executable_sha256":nm,
               "playground_sha256":digest(Path(playground).read_bytes()),
               "source_to_binary_provenance":"NOT-ATTESTED","expected_cells":256},"context mismatch")
    records = report.get("lvl_records")
    require(type(records) is list and len(records)==256,"record denominator")
    exact({k:v for k,v in report.items() if k!="lvl_records"},
          {"protocol":strict_json(parent_raw)["id"],"contract_sha256":digest(parent_raw),
           "matched_target_cells":256,"source_surfaces_per_candidate":16,
           "local_ground_horn_matches":256,"lvl_status":mode,"lvl_executable_sha256":lv,
           "nemo_executable_sha256":nm,"lvl_cells":256,"currentness":"NOT-CHECKED",
           "authorization":"NOT-CHECKED","certification_effect":"NONE",
           "evidence_protocol":ec["id"],"evidence_context_sha256":digest(ctx_raw)},"manifest metadata mismatch")
    replayed = 0
    validated = 0
    for name,record,(cell,doc,gold) in zip(dirs,records,expected_cells(playground),strict=True):
        require(type(record) is dict,"bad record")
        folder = root/name
        inventory(folder,["input.json","run.json"]+(["proof.bin","verify.json"] if closure else []))
        source = folder/"input.json"
        input_raw = hash_file(source,record.get("input_sha256"))
        require(input_raw==bridge.encoded(doc),"input is not reconstructed target")
        run_raw = hash_file(folder/"run.json",record.get("run_response_sha256"))
        response = strict_json(run_raw)
        status = "verified_complete" if closure else "unverified_result"
        bridge.check_result(response,gold,status)
        expected = {"input_sha256":digest(input_raw),"ids":response["ids"],
                    "answer":gold,"status":status,"cell":cell,"directory":name,
                    "run_response_sha256":digest(run_raw)}
        if closure:
            cid = response.get("closure_id")
            require(bridge.hex_id(cid),"bad closure ID")
            proof = folder/"proof.bin"
            proof_raw = hash_file(proof,record.get("proof_sha256"))
            verify_raw = hash_file(folder/"verify.json",record.get("verify_response_sha256"))
            checked = strict_json(verify_raw)
            bridge.check_result(checked,gold,status)
            require(checked.get("ids")==response["ids"] and checked.get("closure_id")==cid,
                    "recorded proof context mismatch")
            expected.update(closure_id=cid,proof_sha256=digest(proof_raw),
                            verify_response_sha256=digest(verify_raw))
            if binary:
                fresh = bridge.execute([binary,"verify",str(source),"--proof",str(proof),
                                        "--id",cid,"--kind","closure"])
                bridge.check_result(fresh,gold,status)
                require(fresh.get("ids")==response["ids"] and fresh.get("closure_id")==cid,
                        "fresh proof context mismatch")
                require(raw_file(source)==input_raw and raw_file(proof)==proof_raw,
                        "proof replay changed evidence")
                replayed += 1
        exact(record,expected,"record or cell identity mismatch: "+name)
        validated += 1
    require(validated==256 and replayed==(256 if binary else 0),"validation denominator")
    return {"protocol":c["id"],"contract_sha256":digest(raw),"bundle_cells":validated,
            "recorded_lvl_status":mode,"independent_proof_replay":
            "VERIFIED-COMPLETE" if binary else "NOT-RUN",
            "independent_proof_cells":replayed,"certification_effect":"NONE",
            "source_to_binary_provenance":"NOT-ATTESTED"}


def verify(root, playground, binary=None, binary_hash=None):
    root = Path(root)
    manifest_raw = raw_file(root/"manifest.json")
    result = validate_payload(root,strict_json(manifest_raw),playground,
                              binary=binary,binary_hash=binary_hash)
    result["manifest_sha256"] = digest(manifest_raw)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle",type=Path)
    cli.add_argument("playground",type=Path)
    cli.add_argument("--lvl")
    cli.add_argument("--lvl-sha256")
    args = cli.parse_args()
    print(json.dumps(verify(args.bundle,args.playground,args.lvl,args.lvl_sha256),sort_keys=True,indent=2))
