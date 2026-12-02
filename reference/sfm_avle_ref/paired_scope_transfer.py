"""Prospective 3x3 world-transfer design for a fixed quantifier pair.

Public population design only; seed and selected confirmation worlds must be
controlled by an independent evaluator after candidate freeze.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import permutations, product
import json
import os
from pathlib import Path

PROTOCOL = "PAIR-SCOPE-WORLD-TRANSFER/0.1.0"
STRATA = ("both-false", "scope-sensitive", "both-true")
PERMS = tuple(permutations(range(3)))


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def matrix(mask):
    require(type(mask) is int and 0 <= mask < 512, "invalid 3x3 mask")
    return tuple(tuple(bool(mask & (1 << (3*i+j))) for j in range(3))
                 for i in range(3))


def orbit(mask):
    a = matrix(mask)
    return tuple(sorted({sum(int(a[i][j]) << (3*r+c)
                             for r,i in enumerate(rows) for c,j in enumerate(cols))
                         for rows,cols in product(PERMS, PERMS)}))


def truth(mask):
    a = matrix(mask)
    return all(any(row) for row in a), any(all(row[j] for row in a) for j in range(3))


def stratum(mask):
    a,b = truth(mask)
    require(not b or a, "quantifier implication violated")
    return "both-true" if b else "scope-sensitive" if a else "both-false"


def novel(mask):
    # A 2x2 matrix expanded by duplicating rows/columns cannot have three
    # distinct rows and three distinct columns.
    a = matrix(mask)
    return len(set(a)) == 3 and len(set(zip(*a))) == 3


def population():
    remaining = set(range(512))
    groups = {k:[] for k in STRATA}
    all_groups = []
    while remaining:
        rep = min(remaining)
        members = orbit(rep)
        require(set(members) <= remaining, "overlapping orbits")
        remaining.difference_update(members)
        s = stratum(rep)
        fresh = novel(rep)
        require(all(stratum(m)==s and novel(m)==fresh for m in members), "orbit not invariant")
        record = {"orbit_id":rep, "stratum":s, "members":list(members)}
        all_groups.append(record)
        if fresh:
            groups[s].append(record)
    require(len(all_groups)==36 and sum(len(g["members"]) for g in all_groups)==512,
            "population mismatch")
    require([len(groups[s]) for s in STRATA]==[3,6,3], "eligible population mismatch")
    return all_groups, groups


def rank(seed, domain, number):
    return sha256(b"PAIR-SCOPE-WORLD-TRANSFER/0.1.0\0"+seed+b"\0"
                  +domain.encode("ascii")+b"\0"+str(number).encode("ascii")).digest()


def sample(seed):
    require(type(seed) is bytes and len(seed)==32, "32-byte evaluator seed required")
    _, groups = population()
    selected = []
    for s in STRATA:
        ordered = sorted(groups[s], key=lambda g:(rank(seed,"orbit:"+s,g["orbit_id"]),g["orbit_id"]))
        for g in ordered[:2]:
            m = min(g["members"],key=lambda m:(rank(seed,"member:"+str(g["orbit_id"]),m),m))
            a,b = truth(m)
            selected.append({"orbit_id":g["orbit_id"],"stratum":s,"mask":m,
                             "matrix":[list(row) for row in matrix(m)],
                             "gold":{"xy":a,"yx":b,"not_xy":not a,"not_yx":not b}})
    # Same world order for every candidate; no adaptive selection.
    selected.sort(key=lambda g:(rank(seed,"presentation",g["orbit_id"]),g["orbit_id"]))
    require(len({g["orbit_id"] for g in selected})==6,"sample orbit collision")
    return {"protocol":PROTOCOL, "seed_sha256":sha256(seed).hexdigest(),
            "worlds":selected,"n_orbits":6,"n_form_world_cells":24,
            "scope":"WORLD-SIZE-TRANSFER-ONLY","status":"EVALUATOR-SAMPLE-NOT-RUN",
            "certification_effect":"NONE"}


def design():
    all_groups, groups = population()
    return {"protocol":PROTOCOL,"n_masks":512,"n_orbits":len(all_groups),
            "all_orbits_by_stratum":dict(Counter(g["stratum"] for g in all_groups)),
            "eligible_orbits_by_stratum":{s:len(groups[s]) for s in STRATA},
            "eligible_orbits":{s:[g["orbit_id"] for g in groups[s]] for s in STRATA},
            "sample_orbits_per_stratum":2,"n_sample_orbits":6,
            "scope":"WORLD-SIZE-TRANSFER-ONLY","status":"PUBLIC-DESIGN",
            "certification_effect":"NONE"}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("design","sample"))
    p.add_argument("--seed-file",type=Path)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.command=="design":
        require(a.seed_file is None and a.output is None,"design takes no seed or output")
        print(json.dumps(design(),sort_keys=True,indent=2))
    else:
        require(a.seed_file is not None and a.output is not None,"sample requires seed and new evaluator-only output")
        value=sample(a.seed_file.read_bytes())
        raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        fd = os.open(a.output, flags, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(raw)
        print(sha256(raw).hexdigest())


if __name__=="__main__":
    main()
