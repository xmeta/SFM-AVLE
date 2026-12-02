"""Verify a data-only LVL census transfer against the actual registered language decoders."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from research.lojban_tavi import lvl_scope_bridge as bridge, lvl_bundle_verify as verifier
from research.lojban_tavi import scope_compare

PIN = "6b9f1a69bb7d6c03ffdba7177da632a1a110dce7"
HERE = bridge.HERE


def check(playground):
    raw = (HERE/"lvl_portable_census.json").read_bytes()
    bridge.require(scope_compare.blob(raw)==PIN,"portable census changed")
    fixture = bridge.strict_json(raw)
    bridge.require(fixture["protocol"]=="SFM-AVLE-LVL-PORTABLE-CENSUS/0.1.0"
                   and fixture["source_commit"]=="fc40b7315b78d2684c4c4b3873587dd0ed107e9b"
                   and fixture["lvl_commit"]=="c0f203d9297bf78b69a57ab125476ec5fca5b640",
                   "wrong source pins")
    templates,atoms,worlds,cells = (fixture[k] for k in ("templates","atoms","worlds","cells"))
    bridge.require((len(templates),len(atoms),len(worlds),len(cells))==(16,32,64,256),"fixture denominator")
    bridge.require(len({bridge.encoded(v) for v in atoms})==32
                   and len({tuple(v) for v in worlds})==64,"duplicate fixture vocabulary")
    records = []
    used_worlds,used_atoms = set(),set()
    for index,(record,(cell,doc,gold)) in enumerate(zip(cells,verifier.expected_cells(playground),strict=True)):
        bridge.require(type(record["template"]) is int and record["template"]==index//16
                       and type(record["mask"]) is int and record["mask"]==index%16
                       and type(record["world"]) is int and 0<=record["world"]<64
                       and type(record["answer"]) is bool and record["answer"]==gold,
                       "fixture cell mismatch")
        template = templates[record["template"]]
        axes = {k:cell[k] for k in ("predicate","direction","scope","negated")}
        verifier.exact(template["axes"],axes,"fixture axes mismatch")
        indices = worlds[record["world"]]
        bridge.require(len(indices)==len(set(indices))==16
                       and all(type(i) is int and 0<=i<32 for i in indices),"invalid world indices")
        used_worlds.add(record["world"])
        used_atoms.update(indices)
        reconstructed = dict(template["document"],facts=[atoms[i] for i in indices])
        bridge.require(bridge.encoded(reconstructed)==bridge.encoded(doc),"fixture target bytes mismatch")
        records.append({"cell":cell,"input_sha256":sha256(bridge.encoded(doc)).hexdigest(),"answer":gold})
    bridge.require(len(records)==256 and len(used_worlds)==64 and len(used_atoms)==32,"coverage mismatch")
    return {"protocol":fixture["protocol"],"fixture_git_blob":PIN,"fixture_sha256":sha256(raw).hexdigest(),
            "source_commit":fixture["source_commit"],"lvl_commit":fixture["lvl_commit"],
            "matched_cells":256,"true_cells":sum(r["answer"] for r in records),"records":records,
            "lvl_execution":"NOT-RUN","certification_effect":"NONE"}


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("playground",type=Path)
    print(json.dumps(check(cli.parse_args().playground),sort_keys=True,indent=2,allow_nan=False))
