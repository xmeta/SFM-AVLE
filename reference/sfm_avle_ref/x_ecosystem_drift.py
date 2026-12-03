"""Descriptive, declared-scope X3 temporal comparison; not certification."""
from itertools import combinations
from math import sqrt, fsum
from pathlib import Path
import argparse
import json

from . import x_evidence_annex as annex

ROOT=annex.ROOT
PATH=ROOT/"reference/fixtures/x-ecosystem-drift-contract.json"
BLOB="d3fe440dfca53bfe00dbcdcba9da6f51422be979"
SCHEMA="X-ECOSYSTEM-DRIFT/0.1.0"
TYPES=("WITHIN-FAMILY-DRIFT","ECOSYSTEM-COMPOSITION-CHANGE")
ROLES=("speaker","listener")
FIXED=("benchmark_id","gold_sha256","procedure_sha256","uncertainty_method","planned")
require=annex.require


def contract():
    raw=PATH.read_bytes()
    require(annex.blob(raw)==BLOB,"contract changed")
    c=annex.load(raw)
    require(c["schema"]==SCHEMA and c["certification_effect"]=="NONE","contract identity")
    for path,pin in c["parents"].items():
        require(annex.blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    require(Path(annex.__file__).resolve()==(ROOT/"reference/sfm_avle_ref/x_evidence_annex.py").resolve(),
            "parent module")
    return c,annex.digest(raw)


def role_map(view):
    return {ch:{d:{r:row[r] for r in ROLES}
                for d,row in cell["directions"].items()}
            for ch,cell in view["ecosystem"]["cells"].items()}


def fixed_scope(view,source):
    return {"profile":source["profile"],"calibration":view["calibration"],
            "calibration_checks":view["calibration_checks"],"leu":view["leu"],
            "formal":view["intrinsic_formal"],
            "cells":{ch:{"acoustic_condition_id":cell["acoustic_condition_id"],
                         "directions":{d:{k:row[k] for k in FIXED}
                                       for d,row in cell["directions"].items()}}
                     for ch,cell in view["ecosystem"]["cells"].items()}}


def identity_without_settings(role):
    return {k:v for k,v in role.items() if k!="settings_sha256"}


def changes(a,b):
    """Return declared system changes in corresponding slots, never pool slots."""
    result=[]
    for ch in sorted(a):
        for d in annex.DIRECTIONS:
            for r in ROLES:
                left,right=a[ch][d][r],b[ch][d][r]
                if not annex.same_json(left,right):
                    result.append({"channel":ch,"direction":d,"role":r,
                                   "changed_fields":sorted(k for k in left if left[k]!=right[k]),
                                   "before":left,"after":right})
    return result


def pair_type(a,b):
    composition=any(x["before"]["kind"]=="AI" and
                    any(k in x["changed_fields"] for k in ("provider","family"))
                    for x in changes(a,b))
    return TYPES[int(composition)]


def compare(manifest_raw,snapshots):
    c,digest=contract()
    m=annex.load(manifest_raw)
    annex.fields(m,("schema","comparison_type","measurement_protocol_sha256","snapshots"),
                 "comparison manifest fields")
    require(m["schema"]==SCHEMA and m["comparison_type"] in TYPES,"comparison identity")
    annex.hash_id(m["measurement_protocol_sha256"])
    require(type(m["snapshots"]) is list and type(snapshots) in (list,tuple) and
            len(snapshots)==len(m["snapshots"])>=2,"snapshot census")
    views,sources,roles,dates=[],[],[],[]
    reasons=[]
    def note(code,**where):
        reasons.append({"reason":code,**where})
    for declared,triple in zip(m["snapshots"],snapshots,strict=True):
        annex.fields(declared,("date","roles"),"declared snapshot fields")
        d=annex.day(declared["date"])
        require(not dates or d>dates[-1],"strictly increasing dates")
        require(type(triple) in (list,tuple) and len(triple)==3,"snapshot original bytes")
        view=annex.validate(*triple)
        source=annex.load(triple[1])
        require(view["evaluation_date"]==d,"snapshot date mismatch")
        rolemap=role_map(view)
        require(annex.same_json(rolemap,declared["roles"]),"declared role mismatch")
        dates.append(d)
        views.append(view)
        sources.append(source)
        roles.append(rolemap)
        if "leu" not in source:
            note("SOURCE-LEU-UNDECLARED",date=d)
        if view["ecosystem"]["unknown_ai_version"]:
            note("UNKNOWN-AI-VERSION",date=d)
        for ch,slot in rolemap.items():
            for r in ROLES:
                a,b=(slot[direction][r] for direction in annex.DIRECTIONS)
                if not annex.same_json(identity_without_settings(a),identity_without_settings(b)):
                    note("DIRECTION-ROLE-IDENTITY-MISMATCH",date=d,channel=ch,role=r)
    reference=fixed_scope(views[0],sources[0])
    for i in range(1,len(views)):
        scope=fixed_scope(views[i],sources[i])
        for key in reference:
            if not annex.same_json(reference[key],scope[key]):
                note("FIXED-SCOPE-MISMATCH",date=dates[i],field=key)
        if views[i]["evidence_status"]!=views[0]["evidence_status"]:
            note("EVIDENCE-ROLE-MISMATCH",date=dates[i])
    has_ai=any(r["kind"]=="AI" for ch in roles[0].values()
               for direction in ch.values() for r in direction.values())
    if not has_ai:
        note("NO-AI-ROLE")
    pair_checks=[]
    # All pairs, not merely adjacent pairs or a single baseline.
    if all(set(r)==set(roles[0]) for r in roles):
        for i,j in combinations(range(len(views)),2):
            a,b=roles[i],roles[j]
            for ch in a:
                for d in annex.DIRECTIONS:
                    for r in ROLES:
                        left,right=a[ch][d][r],b[ch][d][r]
                        if left["kind"]=="HUMAN" and not annex.same_json(left,right):
                            note("HUMAN-ROLE-DRIFT",before=dates[i],after=dates[j],
                                 channel=ch,direction=d,role=r)
            kind=pair_type(a,b)
            pair_checks.append({"before":dates[i],"after":dates[j],"comparison_type":kind,
                                "declared_role_changes":changes(a,b)})
            if kind!=m["comparison_type"]:
                note("COMPARISON-TYPE-MISMATCH",before=dates[i],after=dates[j],actual=kind)
    status=("NOT-COMPARABLE" if reasons else
            "INCOMPLETE" if any(v["ecosystem"]["status"]!="COMPLETE" for v in views)
            else "DESCRIPTIVE-ONLY")
    qs=[v["ecosystem"]["base_x3_q"] for v in views]
    mean=variance=delta=None
    series=None
    if status=="DESCRIPTIVE-ONLY":
        mean=fsum(qs)/len(qs)
        variance=fsum((q-mean)**2 for q in qs)/len(qs)
        delta=qs[-1]-qs[0]
        series={}
        for ch in sorted(roles[0]):
            dirs={d:[v["ecosystem"]["cells"][ch]["directions"][d]["fidelity"] for v in views]
                  for d in annex.DIRECTIONS}
            series[ch]={"directions":dirs,"cell_q":[sqrt(a*b) for a,b in
                        zip(*dirs.values(),strict=True)]}
    return {"schema":SCHEMA,"contract_blob":BLOB,"contract_sha256":digest,
            "manifest_sha256":annex.digest(manifest_raw),"role":c["role"],
            "certification_effect":"NONE","status":status,"reasons":reasons,
            "comparison_type":m["comparison_type"],"measurement_protocol_sha256":m["measurement_protocol_sha256"],
            "comparison_basis":"DECLARED-SCOPE-ONLY","preregistration":"NOT-VERIFIED",
            "provenance":"NOT-VERIFIED","item_pairing":"NOT-VERIFIED",
            "snapshots":views,"dates":dates,"pair_checks":pair_checks,
            "diagnostic":{"snapshot_count":len(views),"base_q_series":qs,
                          "mean":mean,"population_variance":variance,"last_minus_first":delta,
                          "direction_and_cell_series":series},
            "uncertainty":"NOT-ESTIMATED","causal_claim":"NONE","official_scores":"NO-NEW-SCORE"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("files",type=Path,nargs="+",
                        help="base source annex for each snapshot, in date order")
    a=parser.parse_args()
    require(len(a.files)%3==0,"snapshot file triples")
    triples=[tuple(p.read_bytes() for p in a.files[i:i+3])
             for i in range(0,len(a.files),3)]
    print(json.dumps(compare(a.manifest.read_bytes(),triples),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
