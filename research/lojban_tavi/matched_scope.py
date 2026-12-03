"""Public-development matched assertion comparison; not general language evaluation."""
import argparse
import json
from hashlib import sha1, sha256
from pathlib import Path
import subprocess

from sfm_avle_ref import paired_scope as scope, paired_scope_worlds as worlds
from research.tavi import scope as tavi, scope_code as code
from research.lojban_tavi import scope_compare as lojban

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "7f0790a982c7f49a88966f4212b5c779faeaf0ac"
CODE_CONTRACT = "research/tavi/scope_code_contract.json"
DOMAINS = {"A": ("A0", "A1"), "B": ("B0", "B1")}


def blob(data):
    return sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def relations(w):
    """Derive the complete relation table directly from the pinned worlds."""
    result = {}
    for (p,d),mask in zip(worlds.TABLES,worlds.get_world(w).masks,strict=True):
        for i,a in enumerate(DOMAINS["A"]):
            for j,b in enumerate(DOMAINS["B"]):
                u,v = (a,b) if d=="xy" else (b,a)
                result[p,u,v] = bool(mask & (1 << (2*i+j)))
    return result


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def contract():
    raw = (HERE/"matched_scope_contract.json").read_bytes()
    require(blob(raw)==PIN,"contract changed")
    c=json.loads(raw)
    for path,pin in c["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    # The frozen scope-code contract also binds its alphabet-defining
    # compact.py dependency. Validate it even in a standalone comparison.
    code_contract=json.loads((ROOT/CODE_CONTRACT).read_bytes())
    for path,pin in code_contract["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin,"scope-code parent changed: "+path)
    require(tuple(code_contract["channel"]["alphabet"])==code.ALPHABET,
            "scope-code alphabet changed")
    return c,sha256(raw).hexdigest()


def independent_truth(axes,w):
    p,d,s,n=axes
    mask=worlds.get_world(w).masks[worlds.TABLES.index((p,d))]
    # Row nonemptiness for forall x exists y; a full column for exists y forall x.
    if s=="xy":
        truth=bool(mask & 3) and bool(mask & 12)
    elif s=="yx":
        truth=(mask & 5)==5 or (mask & 10)==10
    else:
        raise ValueError("invalid scope")
    return truth != n


def prepare():
    c,pin=contract()
    require(c["population"]["world_ids"]==list(worlds.WORLDS),"world mismatch")
    lc=json.loads((HERE/"scope_contract.json").read_bytes())
    names=c["population"]["base_names"]
    rows=[]
    for item in scope.build()["items"]:
        p,d,s,n=scope.axes(item["ast"])
        meaning=("assert",p,d,s,n)
        surfaces={lang:item["surfaces"][lang]["base"] for lang in ("ja","en","mini")}
        for lang in surfaces:
            require(surfaces[lang]==scope.encode(lang,item["ast"],tuple(names[lang])),
                    "registered names mismatch")
        surfaces["lojban"]=lojban.surface(lc,p,d,s,n,tuple(names["lojban"]))
        surfaces["tavi"]=tavi.encode(*meaning,tuple(names["tavi"]))
        for reg in ("scope-2","scope-3","scope-4"):
            surfaces[reg]=code.encode(reg,*meaning)
        rows.append({"id":item["id"],"ast":item["ast"],"meaning":meaning,"surfaces":surfaces})
    require(len(rows)==c["population"]["structures"]==16,"population mismatch")
    require(all(len({r["surfaces"][arm] for r in rows})==16 for arm in c["candidates"]),
            "candidate collision")
    return c,pin,rows


def run(playground):
    c,pin,rows=prepare()
    msgs=[r["surfaces"]["lojban"] for r in rows]
    proc=subprocess.run(["node",str(HERE/"parse_scope.mjs"),str(HERE/"scope_contract.json"),
                         str(playground)],input=json.dumps(msgs),text=True,
                        capture_output=True,check=True,timeout=120)
    parsed=json.loads(proc.stdout)
    require(isinstance(parsed,list) and len(parsed)==len(rows),"parser response count")
    report={}
    for arm in c["candidates"]:
        matches=truth_matches=0
        costs=[]
        failures=[]
        for i,r in enumerate(rows):
            msg=r["surfaces"][arm]
            costs.append((len(msg.encode("utf-8")),len(msg)))
            expected=r["meaning"]
            decoded=None
            try:
                if arm in ("ja","en","mini"):
                    decoded=("assert",*scope.axes(scope.decode(arm,msg)))
                elif arm=="tavi":
                    decoded=tavi.decode(msg)
                elif arm=="lojban":
                    ir=parsed[i]
                    if ir.get("status")!="OK":
                        raise ValueError(ir.get("status","missing parser status"))
                    decoded=tuple(ir[k] for k in ("act","predicate","direction","scope","negated"))
                else:
                    decoded=code.decode(arm,msg)
            except ValueError as exc:
                failures.append({"id":r["id"],"kind":"decode","detail":str(exc)})
                continue
            matches+=decoded==expected
            if decoded!=expected:
                failures.append({"id":r["id"],"kind":"structure","observed":decoded})
            # All candidates' truth is evaluated from decoded structure, not intended gold.
            for w in c["population"]["world_ids"]:
                gold=independent_truth(expected[1:],w)
                require(gold==worlds.evaluate(r["ast"],w),"independent gold disagreement")
                if arm=="tavi":
                    act,truth=tavi.interpret(msg,DOMAINS,relations(w))
                elif arm.startswith("scope-"):
                    act,truth=tavi.interpret(tavi.encode(*decoded),DOMAINS,relations(w))
                elif arm=="lojban":
                    act=decoded[0]
                    truth=lojban.evaluate(parsed[i],DOMAINS,relations(w))
                else:
                    act=decoded[0]
                    truth=worlds.evaluate(scope.ast(*decoded[1:]),w)
                truth_matches+=act=="assert" and truth==gold
                if act!="assert" or truth!=gold:
                    failures.append({"id":r["id"],"kind":"world","world":w})
        nbytes=sum(a for a,_ in costs)
        qualified=matches==16 and truth_matches==128 and not failures
        report[arm]={"structure_matches":matches,"structure_denominator":16,
                     "world_matches":truth_matches,"world_denominator":128,
                     "utf8_bytes_total":nbytes,
                     "unicode_codepoints_total":sum(b for _,b in costs),
                     "with_one_byte_framing":nbytes+16,
                     "cost_qualified":qualified,"failures":failures}
    # Do not rank a shortened, failed representation as a successful language.
    groups={}
    for arm,r in report.items():
        if r["cost_qualified"]:
            groups.setdefault(r["utf8_bytes_total"],[]).append(arm)
    return {"protocol":c["protocol"],"contract_sha256":pin,
            "evidence_role":c["evidence_role"],"certification_effect":"NONE",
            "candidates":report,
            "pinned_source_bytes":{path:len((ROOT/path).read_bytes()) for path in sorted(
                set(c["parents"]) | set(json.loads((ROOT/CODE_CONTRACT).read_bytes())["parents"]))},
            "qualified_length_order":[{"utf8_bytes":k,"candidates":sorted(groups[k])}
                                      for k in sorted(groups)],
            "questions":"NOT-COMPARABLE-NOT-REGISTERED-FOR-ALL",
            "shared_resource_acquisition":"NOT-MEASURED",
            "runtime_closure":"NOT-MEASURED","learning":"NOT-MEASURED",
            "human":"NOT-MEASURED","ai":"NOT-MEASURED","audio":"NOT-MEASURED",
            "cross_language_fault_rates":"NOT-COMPARABLE",
            "scope":"Matched assertion-only finite formal text; no empirical Pareto or language-wide rank."}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("playground",type=Path)
    print(json.dumps(run(p.parse_args().playground),sort_keys=True,indent=2))
