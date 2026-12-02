"""Finite semantic bridge to LVL json/v1; independent local check plus optional actual LVL."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile

from research.lojban_tavi import scope_compare
from research.tavi import scope, scope_audit
from sfm_avle_ref import paired_scope

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "9f3e4bb611f3fc3bc913eb1f57aa7ab08ebf64f0"
DOMAINS = {"x": ("a0", "a1"), "y": ("b0", "b1")}
PREDS = ("see", "help")
DIRECTIONS = ("xy", "yx")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def atom(predicate, *args):
    return {"predicate": predicate, "args": [{"const": v} for v in args]}


def rail(p, d, value):
    return p + "_" + d + ("_t" if value else "_f")


def world(p, d, mask):
    return {(q, e, a, b): bool(mask & (1 << (2*i+j))) ^ ((q,e)!=(p,d))
            for q,e in product(PREDS,DIRECTIONS)
            for i,x in enumerate(DOMAINS["x"]) for j,y in enumerate(DOMAINS["y"])
            for a,b in [(x,y) if e=="xy" else (y,x)]}


def lower(axes, domains, relations):
    act,p,d,s,n = axes
    require(act=="assert" and p in PREDS and d in DIRECTIONS and s in DIRECTIONS
            and type(n) is bool, "unsupported axes")
    require(domains == DOMAINS, "unsupported domains")
    keys = {(q,e,a,b) for q,e in product(PREDS,DIRECTIONS)
            for a,b in product(domains[e[0]],domains[e[1]])}
    require(set(relations)==keys and all(type(v) is bool for v in relations.values()),
            "world must be complete and Boolean")
    # Duality: not Qx Qy R = dual(Qx) dual(Qy) not R.
    # Explicit false rail is justified only by complete input.
    forall = {"x":not n,"y":n}
    outer,inner = s
    sorts = {v:list(values) for v,values in domains.items()} | {"flag":["ok"]}
    predicates = {rail(q,e,t):list(e) for q,e,t in product(PREDS,DIRECTIONS,(False,True))}
    predicates.update({"inner":[outer],"sat":["flag"]})
    facts = [atom(rail(q,e,relations[q,e,a,b]),a,b) for q,e,a,b in sorted(keys)]
    rules = []
    def combine(head,body,universal):
        if universal:
            rules.append({"head":head,"body":body})
        else:
            rules.extend({"head":head,"body":[item]} for item in body)
    for u in domains[outer]:
        body = []
        for v in domains[inner]:
            env = {outer:u,inner:v}
            body.append(atom(rail(p,d,not n),env[d[0]],env[d[1]]))
        combine(atom("inner",u),body,forall[inner])
    query = atom("sat","ok")
    combine(query,[atom("inner",u) for u in domains[outer]],forall[outer])
    return {"version":1,"schema":{"version":1,"sorts":sorts,"predicates":predicates},
            "rules":rules,"facts":facts,"query":{"kind":"exists","atom":query}}


def ground_key(doc, a):
    pred = a["predicate"]
    args = tuple(t["const"] for t in a["args"])
    signature = doc["schema"]["predicates"][pred]
    require(len(args)==len(signature) and all(v in doc["schema"]["sorts"][s]
            for v,s in zip(args,signature,strict=True)), "ill-typed ground atom")
    return (pred,*args)


def local_fixed_point(doc):
    """Independent ground Horn evaluator; not LVL and not a proof checker."""
    known = {ground_key(doc,a) for a in doc["facts"]}
    clauses = [(ground_key(doc,r["head"]),{ground_key(doc,a) for a in r["body"]})
               for r in doc["rules"]]
    require(all(body for _,body in clauses), "empty Horn body")
    while True:
        next_set = known | {head for head,body in clauses if body <= known}
        if next_set == known:
            return ground_key(doc,doc["query"]["atom"]) in known
        known = next_set


def encoded(doc):
    return (json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()


def checked_binary(path, digest):
    path = Path(path).resolve(strict=True)
    require(len(digest)==64 and sha256(path.read_bytes()).hexdigest()==digest,
            "unapproved executable digest")
    return str(path)


def execute(argv):
    return json.loads(subprocess.run(argv,check=True,capture_output=True,text=True,timeout=60).stdout)


def check_result(result, expected, status):
    require(isinstance(result, dict), "LVL result mismatch")
    answer = result.get("answer")
    require(isinstance(answer, dict) and type(answer.get("value")) is bool,
            "LVL result mismatch")
    require(result.get("format_version") == 1 and result.get("status") == status
            and answer == {"kind": "exists", "value": expected}
            and result.get("freshness") == "not_checked"
            and result.get("authorization") == "not_checked",
            "LVL result mismatch")


def run_lvl(binary, nemo, nemo_hash, doc, gold, folder, cell=None):
    source = folder / "input.json"
    proof = folder / "proof.bin"
    raw_input = encoded(doc)
    source.write_bytes(raw_input)
    args = [binary,"run",str(source)]
    if nemo:
        args += ["--nemo",nemo,"--nemo-sha256",nemo_hash,"--out",str(proof)]
    result = execute(args)
    check_result(result,gold,"verified_complete" if nemo else "unverified_result")
    record = {"input_sha256":sha256(raw_input).hexdigest(),"ids":result["ids"],
              "answer":gold,"status":result["status"]}
    if cell is not None:
        record["cell"] = cell
    if nemo:
        cid = result.get("closure_id")
        require(isinstance(cid, str) and len(cid) == 64
                and all(c in "0123456789abcdef" for c in cid), "bad closure ID")
        require(proof.is_file(), "missing closure proof")
        checked = execute([binary,"verify",str(source),"--proof",str(proof),
                           "--id",cid,"--kind","closure"])
        check_result(checked,gold,"verified_complete")
        require(checked.get("ids")==result["ids"] and checked.get("closure_id")==cid,
                "proof context mismatch")
        record.update({"closure_id":cid,"proof_sha256":sha256(proof.read_bytes()).hexdigest()})
        proof.unlink()
    return record


def run(playground, binary=None, binary_hash=None, nemo=None, nemo_hash=None):
    raw = (HERE/"lvl_scope_contract.json").read_bytes()
    require(scope_compare.blob(raw)==PIN,"bridge contract changed")
    c = json.loads(raw)
    for path,pin in c["parents"].items():
        require(scope_compare.blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    require(bool(binary)==bool(binary_hash) and bool(nemo)==bool(nemo_hash) and (not nemo or binary),
            "binary and approved digest must be paired")
    if binary:
        binary = checked_binary(binary,binary_hash)
    if nemo:
        nemo = checked_binary(nemo,nemo_hash)
    lc = json.loads((HERE/"scope_contract.json").read_bytes())
    tc = json.loads((ROOT/"research/tavi/scope_contract.json").read_bytes())
    rows = paired_scope.build()["items"]
    lmsgs,tmsgs,axes_list = [],[],[]
    for row in rows:
        p,d,s,n = paired_scope.axes(row["ast"])
        axes_list.append(("assert",p,d,s,n))
        lmsgs.append(scope_compare.surface(lc,p,d,s,n,tuple(lc["census"]["canonical_lojban"])))
        tmsgs.append(scope_audit.registered_surface(tc,"assert",p,d,s,n,
                                                   tuple(lc["census"]["canonical_tavi"])))
    require(len(rows)==len(set(lmsgs))==len(set(tmsgs))==16,"surface denominator")
    proc = subprocess.run(["node",str(HERE/"parse_scope.mjs"),str(HERE/"scope_contract.json"),str(playground)],
                          input=json.dumps(lmsgs),text=True,capture_output=True,check=True,timeout=120)
    decoded = json.loads(proc.stdout)
    require(len(decoded)==16,"parser response count")
    records = []
    cells = 0
    with tempfile.TemporaryDirectory(prefix="sfm-lvl-") as temp:
        folder = Path(temp)
        for row,expected,ir,tmsg in zip(rows,axes_list,decoded,tmsgs,strict=True):
            require(ir["status"]=="OK","Lojban surface rejected")
            la = tuple(ir[k] for k in ("act","predicate","direction","scope","negated"))
            ta = scope.decode(tmsg)
            require(la==ta==expected,"decoder axes mismatch")
            _,p,d,s,n = expected
            for mask,gold in enumerate(row["world_truth"]):
                require(gold==scope_audit.oracle(s,n,mask),"parent oracle mismatch")
                w = world(p,d,mask)
                left,right = lower(la,DOMAINS,w),lower(ta,DOMAINS,w)
                require(encoded(left)==encoded(right),"target mismatch")
                require(local_fixed_point(left)==gold,"finite Horn semantics mismatch")
                # Actual Tavi interpreter independently evaluates the same 2x2 world.
                native = {(q,a,b):value for (q,e,a,b),value in w.items()}
                require(scope.interpret(tmsg,{"A":DOMAINS["x"],"B":DOMAINS["y"]},native)
                        ==("assert",gold),"Tavi runtime mismatch")
                cells += 1
                if binary:
                    cell = {"predicate":p,"direction":d,"scope":s,"negated":n,"mask":mask}
                    records.append(run_lvl(binary,nemo,nemo_hash,left,gold,folder,cell))
    require(cells==256 and len(records)==(256 if binary else 0),"denominator mismatch")
    return {"protocol":c["id"],"contract_sha256":sha256(raw).hexdigest(),
            "matched_target_cells":cells,"source_surfaces_per_candidate":16,
            "local_ground_horn_matches":cells,"lvl_status":
            ("VERIFIED-COMPLETE" if nemo else "REFERENCE-UNVERIFIED" if binary else "NOT-RUN"),
            "lvl_executable_sha256":binary_hash,"nemo_executable_sha256":nemo_hash,
            "lvl_cells":len(records),"lvl_records":records,
            "currentness":"NOT-CHECKED","authorization":"NOT-CHECKED","certification_effect":"NONE"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("playground",type=Path)
    cli.add_argument("--lvl")
    cli.add_argument("--lvl-sha256")
    cli.add_argument("--nemo")
    cli.add_argument("--nemo-sha256")
    args = cli.parse_args()
    print(json.dumps(run(args.playground,args.lvl,args.lvl_sha256,args.nemo,args.nemo_sha256),
                     sort_keys=True,indent=2))
