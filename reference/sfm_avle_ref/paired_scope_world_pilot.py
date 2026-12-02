"""Public 4-world diagnostic panel and structured-input comparison arm.

Design only; no execution, external registration, or independent holdout.
"""
from copy import deepcopy
from itertools import combinations
import json

from . import paired_scope_choice as choice, paired_scope_worlds as worlds
from . import paired_scope_plan as plan

PROTOCOL = "PAIR-SCOPE-WORLD-PILOT-DESIGN/0.1.0"
PARENT_PIN = "a7f365fadceb8a2947766b80ab04cb99515886d1dd17114fcf9d20f94e69e98a"
PANEL = ("w01", "w03", "w05", "w07")
ARMS = ("en", "mini", "ja", "ast")
AXES = ("predicate", "direction", "scope", "negation")
AST_RULES = (
    "Interpret the following structured formula as data. Quantifiers are in "
    "outer-to-inner order and bind the remaining formula. forall means every "
    "member of the indicated domain; exists means at least one. Arguments "
    "are ordered agent, target. Predicate see means seeing; help means helping. "
    "outer_negation true negates the whole quantified formula. "
    "Variables are bound; use the complete supplied world."
)
require = plan.require


def build():
    parent = plan.build(choice.CONTRAST)
    require(plan.digest(plan.encoded(parent)) == PARENT_PIN, "parent plan changed")
    census = choice.scope.build()
    items = census["items"]
    by_id = {r["case_id"]: r for r in parent["cases"]}
    rows = []
    signatures = {}
    pairs = []
    # First ID in each fixed stratum, selected by design, never response.
    require(PANEL == tuple(next(k for k,v in worlds.WORLDS.items() if v.contrast == s)
                           for s in ("control", "scope", "predicate", "direction")),
            "panel definition changed")
    for i,item in enumerate(items):
        item_id = item["id"]
        signatures[item_id] = []
        for j,w in enumerate(PANEL):
            base = by_id[f"en:{item_id}:base:contrast-{w}"]
            gold = base["gold"]
            signatures[item_id].append(gold["truth"])
            offset = (i+j) % len(ARMS)
            for arm in ARMS[offset:]+ARMS[:offset]:
                lang = "en" if arm=="ast" else arm
                row = deepcopy(by_id[f"{lang}:{item_id}:base:contrast-{w}"])
                require(row["gold"]==gold, "gold mismatch across arms")
                parent_ordinal = row.pop("ordinal")
                if arm=="ast":
                    payload = json.loads(row["payload_utf8"])
                    payload["state"] = (AST_RULES+"\nFormula:\n"+
                        json.dumps(item["ast"],sort_keys=True,separators=(",",":"))+
                        "\n"+worlds.world_text(w))
                    body = plan.wire(payload)
                    row.update(case_id=f"ast:{item_id}:base:contrast-{w}",language=arm,
                               payload_utf8=body.decode(),payload_sha256=plan.digest(body))
                    parent_ordinal = None
                rows.append({"sequence":len(rows),"parent_ordinal":parent_ordinal,**row})
    require(len(rows)==256 and len({r["case_id"] for r in rows})==256,"panel coverage")
    require(len({tuple(s) for s in signatures.values()})==16,"signature collision")
    for axis in AXES:
        for a,b in worlds.minimal_pairs(items,axis):
            for j,w in enumerate(PANEL):
                pairs.append({"axis":axis,"world":w,"item_ids":[a,b],
                              "expected_flip":signatures[a][j]!=signatures[b][j]})
    require(len(pairs)==128,"pair coverage")
    return {"protocol":PROTOCOL,"parent_plan_sha256":PARENT_PIN,
            "evidence_role":"PUBLIC-DEVELOPMENT","certification_effect":"NONE",
            "execution_status":"NOT-RUN","confirmation_status":"NOT-REGISTERED",
            "panel":list(PANEL),"arms":list(ARMS),"n_requests":len(rows),
            "n_semantic_cells":64,"signatures":signatures,
            "worlds":[v for v in parent["worlds"] if v["id"] in PANEL],
            "clusters":parent["clusters"],"pairs":pairs,"rows":rows,
            "scope":"Structured-input control is another representation, not pure reasoning."}


def verify(raw,pin):
    require(type(raw) is bytes and type(pin) is str and plan.digest(raw)==pin,
            "registered plan digest mismatch")
    require(raw==plan.encoded(build()),"design reconstruction mismatch")


def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("generate","verify"))
    p.add_argument("--file",type=Path,required=True)
    p.add_argument("--sha256")
    a=p.parse_args()
    if a.command=="generate":
        require(a.sha256 is None,"generate takes no digest")
        raw=plan.encoded(build())
        with a.file.open("xb") as out:
            out.write(raw)
        print(plan.digest(raw))
    else:
        verify(a.file.read_bytes(),a.sha256)
        print("VERIFIED (PUBLIC-DESIGN, NOT-RUN)")


if __name__=="__main__":
    main()
