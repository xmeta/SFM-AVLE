"""Coherent concept replacement and absent-definition controls, fixed census."""
from collections import Counter
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

from research.tavi import defined_concept as candidate

PATH = Path(__file__).resolve().with_name("definition_fault_contract.json")
BLOB = "be1acaa099da0723b7b19839ecffd30b0103cfbb"
ROOT = PATH.parents[2]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def contract():
    raw = PATH.read_bytes()
    require(blob(raw) == BLOB, "contract changed")
    c = json.loads(raw)
    for path, expected in c["parent_blobs"].items():
        require(blob((ROOT / path).read_bytes()) == expected, "parent changed: " + path)
    require(Path(candidate.__file__).resolve() == (ROOT / "research/tavi/defined_concept.py").resolve(),
            "candidate module path")
    return c, sha256(raw).hexdigest()


def body(concept):
    q, op, direction, neg = concept
    mark = lambda node: ["no"] if neg == node else []
    return (mark("whole") + [{"all": "ba", "any": "bi"}[q], {"and": "ke", "or": "ko"}[op]]
            + mark("p") + ["po", "tu"] + mark("r") + ["ro"]
            + (["pu", "tu"] if direction == "xy" else ["tu", "pu"]))


def definition(concept):
    return " ".join(["di", "nu"] + body(concept))


def message(context, concept=None):
    q, op = context
    prefix = ["da", {"all": "ba", "any": "bi"}[q], {"and": "ke", "or": "ko"}[op], "so", "pu"]
    return " ".join(prefix + (["nu", "pu"] if concept is None else body(concept)))


def ast(concept, context):
    q, op, direction, neg = concept
    a, b = ("p", 1), ("r", 0, 1) if direction == "xy" else ("r", 1, 0)
    if neg == "p":
        a = ("not", a)
    if neg == "r":
        b = ("not", b)
    d = ("q", q, (op, a, b))
    if neg == "whole":
        d = ("not", d)
    return ("q", context[0], (context[1], ("s", 0), d))


def gold(concept, context, world_count):
    """Packed truth vector with one bit per complete world; no candidate calls."""
    full = (1 << world_count) - 1
    columns = [sum(1 << w for w in range(world_count) if w & (1 << i)) for i in range(8)]
    q, op, direction, neg = concept

    def combine(kind, a, b):
        return a & b if kind in ("all", "and") else a | b

    ds = []
    for x in (0, 1):
        terms = []
        for y in (0, 1):
            p = columns[y] ^ (full if neg == "p" else 0)
            r = columns[4 + (2*x+y if direction == "xy" else 2*y+x)]
            r ^= full if neg == "r" else 0
            terms.append(combine(op, p, r))
        ds.append(combine(q, *terms) ^ (full if neg == "whole" else 0))
    return combine(context[0], *(combine(context[1], columns[2+x], ds[x]) for x in (0, 1)))


def run():
    c, digest = contract()
    p, e = c["population"], c["expected"]
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-DEFINITION-FAULT/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-TEXT", "NONE"), "identity")
    concepts = list(product(p["quantifiers"], p["connectives"], p["orientations"], p["negations"]))
    contexts = list(product(p["quantifiers"], p["connectives"]))
    worlds = p["worlds"]
    require(len(concepts) == len(set(concepts)) == p["concepts"] and
            len(contexts) == len(set(contexts)) == p["contexts"], "population")
    expected_ast = {(d, t): ast(d, t) for d in concepts for t in contexts}
    expected_vector = {(d, t): gold(d, t, worlds) for d in concepts for t in contexts}
    verified = {}

    def observe(actual, transmitted, intended, ctx):
        require(actual == expected_ast[transmitted, ctx], "decoded structure")
        if actual not in verified:
            verified[actual] = sum(1 << w for w in range(worlds) if candidate.evaluate(actual, w))
        vector = verified[actual]
        require(vector == expected_vector[transmitted, ctx], "decoded truth")
        return actual != expected_ast[intended, ctx], (vector ^ expected_vector[intended, ctx]).bit_count()

    def new_row():
        return {"events": 0, "request_slots": 0, "structural_mismatches": 0,
                "world_cells": 0, "truth_mismatches": 0, "distinguishable_request_slots": 0,
                "affected_slots_histogram": Counter(), "by_context_truth_mismatches": [0]*len(contexts)}

    def record(row, outcomes):
        row["events"] += 1
        row["request_slots"] += len(outcomes)
        row["world_cells"] += len(outcomes)*worlds
        row["structural_mismatches"] += sum(s for s, _ in outcomes)
        row["truth_mismatches"] += sum(d for _, d in outcomes)
        affected = sum(d > 0 for _, d in outcomes)
        row["distinguishable_request_slots"] += affected
        row["affected_slots_histogram"][str(affected)] += 1
        for i, (_, d) in enumerate(outcomes):
            row["by_context_truth_mismatches"][i] += d

    reuse, inline = new_row(), new_row()
    missing = {"reuse_attempts": 0, "reuse_rejected": 0, "inline_attempts": 0, "inline_recovered": 0}
    for d in concepts:
        for t in contexts:
            fresh = candidate.Session()
            missing["reuse_attempts"] += 1
            try:
                fresh.request(message(t), "reuse")
            except ValueError as exc:
                require(str(exc) == "undefined concept", "unexpected rejection")
                missing["reuse_rejected"] += 1
            else:
                raise ValueError("missing definition accepted")
            missing["inline_attempts"] += 1
            require(observe(fresh.request(message(t, d), "inline"), d, d, t) == (False, 0),
                    "inline depends on definition")
            missing["inline_recovered"] += 1

    pairs = 0
    for intended, wrong in product(concepts, repeat=2):
        if intended == wrong:
            continue
        pairs += 1
        s = candidate.Session()
        s.install(definition(wrong))
        record(reuse, [observe(s.request(message(t), "reuse"), wrong, intended, t) for t in contexts])
        for slot in range(len(contexts)):
            s = candidate.Session()
            outcomes = []
            for i, t in enumerate(contexts):
                transmitted = wrong if i == slot else intended
                outcomes.append(observe(s.request(message(t, transmitted), "inline"), transmitted, intended, t))
            record(inline, outcomes)
    for row in (reuse, inline):
        row["affected_slots_histogram"] = dict(row["affected_slots_histogram"])
    results = {"concepts": len(concepts), "contexts": len(contexts), "worlds": worlds,
               "ordered_pairs": pairs, "reuse": reuse, "inline": inline, "missing": missing}
    require(results == e and pairs == p["ordered_distinct_concept_pairs"], "registered results")
    return {"protocol": c["protocol"], "contract_blob": BLOB, "contract_sha256": digest,
            "evidence_role": c["role"], "certification_effect": c["certification_effect"],
            "results": results, "verified_ast_vectors": len(verified),
            "empirical_fault_probability": "NOT-MEASURED", "repair": "NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
