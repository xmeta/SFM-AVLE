"""Research-only two-binder, two-atom compound register."""
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

PATH = Path(__file__).resolve().with_name("compound_scope_contract.json")
BLOB = "1fff773a13d93e5a079e97966805e6a5e682fda8"
Q = {"ba": "forall", "bi": "exists"}
OPS = {"ke": "and", "ko": "or"}
REFS = ("pu", "tu")
MODES = ("named", "position")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def contract():
    raw = PATH.read_bytes()
    require(sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest() == BLOB,
            "contract changed")
    return json.loads(raw), sha256(raw).hexdigest()


def encode(mode, meaning):
    qs, left, right, op, neg = meaning
    require(mode in MODES and len(qs) == 2 and all(q in Q.values() for q in qs)
            and all(type(x) is tuple and len(x) == 2 and all(type(i) is int and i in (0, 1) for i in x)
                    for x in (left, right)) and op in OPS.values()
            and neg in ("none", "whole", "left", "right"), "meaning")
    words = ["da"]
    for i, q in enumerate(qs):
        words.append(next(k for k, v in Q.items() if v == q))
        if mode == "named":
            words.append(REFS[i])
    if neg == "whole":
        words.append("no")
    words.append(next(k for k, v in OPS.items() if v == op))
    for node, pred, args in (("left", "ro", left), ("right", "so", right)):
        if neg == node:
            words.append("no")
        words.extend([pred, *(REFS[i] for i in args)])
    return " ".join(words)


def decode(mode, text):
    require(mode in MODES and type(text) is str, "register")
    words = text.split(" ")
    require(all(words) and words[0] == "da", "frame")
    pos = 1
    def take():
        nonlocal pos
        require(pos < len(words), "truncated")
        v = words[pos]
        pos += 1
        return v
    qs, names = [], []
    for i in range(2):
        q = take()
        require(q in Q, "quantifier")
        qs.append(Q[q])
        if mode == "named":
            name = take()
            require(name in REFS and name not in names, "name")
            names.append(name)
    if mode == "position":
        names = REFS
    neg = "none"
    def maybe_neg(node):
        nonlocal neg, pos
        if pos < len(words) and words[pos] == "no":
            require(neg == "none", "multiple negations")
            neg = node
            pos += 1
    maybe_neg("whole")
    op = take()
    require(op in OPS, "connective")
    args = []
    for node, pred in (("left", "ro"), ("right", "so")):
        maybe_neg(node)
        require(take() == pred, "predicate")
        pair = (take(), take())
        require(all(ref in names for ref in pair), "unbound reference")
        args.append(tuple(names.index(ref) for ref in pair))
    require(pos == len(words), "trailing input")
    return tuple(qs), args[0], args[1], OPS[op], neg


def evaluate(meaning, mask):
    """Recursive quantification, explicit relation dictionaries."""
    qs, left, right, op, neg = meaning
    require(type(mask) is int and 0 <= mask < 256, "world")
    tables = tuple({xy: bool(mask & (1 << (offset + 2*xy[0] + xy[1])))
                    for xy in product((0, 1), repeat=2)} for offset in (0, 4))
    def rec(env):
        if len(env) == 2:
            a = tables[0][tuple(env[i] for i in left)]
            b = tables[1][tuple(env[i] for i in right)]
            a = a != (neg == "left")
            b = b != (neg == "right")
            return ((a and b) if op == "and" else (a or b)) != (neg == "whole")
        vals = [rec(env + (v,)) for v in (0, 1)]
        return all(vals) if qs[len(env)] == "forall" else any(vals)
    return rec(())


def gold(meaning, mask):
    """Independent bit-vector evaluation; each bit is a binder assignment."""
    qs, left, right, op, neg = meaning
    vectors = []
    for args, offset, node in ((left, 0, "left"), (right, 4, "right")):
        v = 0
        for k in range(4):
            coords = (k >> 1, k & 1)
            j = offset + 2*coords[args[0]] + coords[args[1]]
            v |= ((mask >> j) & 1) << k
        vectors.append(v ^ (15 if neg == node else 0))
    v = (vectors[0] & vectors[1]) if op == "and" else (vectors[0] | vectors[1])
    if neg == "whole":
        v ^= 15
    for q in reversed(qs):
        v = ((v & (v >> 1)) if q == "forall" else (v | (v >> 1)))
        v = (v & 1) | ((v >> 1) & 2)
    return bool(v & 1)


def surface(c, mode, meaning):
    """Contract-derived literal surface, independent of candidate tables."""
    qs, left, right, op, neg = meaning
    lex = c["vocabulary"]
    refs = lex["names"]
    prefix = [lex["act"]]
    for i, q in enumerate(qs):
        prefix += [lex["quantifiers"][q]]
        if mode == "named":
            prefix += [refs[i]]
    def marker(node):
        return [lex["negation"]] if neg == node else []
    return " ".join(prefix + marker("whole") + [lex["connectives"][op]]
                    + marker("left") + [lex["predicates"][0]] + [refs[i] for i in left]
                    + marker("right") + [lex["predicates"][1]] + [refs[i] for i in right])


def run():
    c, digest = contract()
    p, expected = c["population"], c["expected"]
    require(c["protocol"] == "TAVI-COMPOUND-SCOPE/0.1.0"
            and c["role"] == "PUBLIC-DEVELOPMENT-FORMAL-TEXT"
            and c["certification_effect"] == "NONE", "contract identity")
    rows = list(product(product(p["quantifiers"], repeat=2),
                        map(tuple, p["argument_pairs"]), map(tuple, p["argument_pairs"]),
                        p["connectives"], p["negations"]))
    require(len(rows) == len(set(rows)) == p["structures"] == expected["structures"], "population")
    reports = {m: {"structures": 0, "world_cells": 0, "tokens": 0, "ascii_bytes": 0}
               for m in c["grammar"]}
    seen = {m: set() for m in reports}
    for meaning in rows:
        decoded = {}
        for mode, row in reports.items():
            msg = surface(c, mode, meaning)
            require(encode(mode, meaning) == msg and msg not in seen[mode], "surface")
            seen[mode].add(msg)
            decoded[mode] = decode(mode, msg)
            require(decoded[mode] == meaning, "structure")
            row["structures"] += 1
            row["tokens"] += len(msg.split())
            row["ascii_bytes"] += len(msg.encode("ascii"))
        for mask in range(p["worlds"]):
            truth = gold(meaning, mask)
            for mode, row in reports.items():
                require(evaluate(decoded[mode], mask) == truth, "truth mismatch")
                row["world_cells"] += 1
    for mode, row in reports.items():
        require(row == {"structures": expected["structures"], "world_cells": expected["world_cells"],
                        "tokens": expected[mode + "_tokens"], "ascii_bytes": expected[mode + "_bytes"]},
                "registered costs")
    return {"protocol": c["protocol"], "contract_sha256": digest, "contract_blob": BLOB,
            "evidence_role": c["role"], "certification_effect": c["certification_effect"],
            "candidates": reports, "learning": "NOT-MEASURED", "audio": "NOT-MEASURED",
            "faults": "NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
