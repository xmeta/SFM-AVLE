"""Closed lexical-scope trees; bounded research census, not normative."""
from collections import Counter
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

PATH = Path(__file__).resolve().with_name("lexical_scope_contract.json")
BLOB = "c541191bb4ae099512ddfb34cd7f6eb08a876f2c"
QUANTS = {"ba": "forall", "bi": "exists"}
OPS = {"ke": "and", "ko": "or"}
REFS = ("pu", "tu")
MODES = ("named", "absolute", "relative")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def contract():
    raw = PATH.read_bytes()
    require(sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest() == BLOB,
            "contract changed")
    return json.loads(raw), sha256(raw).hexdigest()


def tree(meaning):
    qx, qy, shape, args, op, neg = meaning
    def wrap(node, body):
        return ("not", body) if neg == node else body
    p = wrap("p", ("p", 0))
    r = wrap("r", ("r", *args))
    if shape == "prefix":
        inner = wrap("inner", ("q", qy, wrap("connective", (op, p, r))))
        return ("q", qx, inner)
    inner = wrap("inner", ("q", qy, r))
    return ("q", qx, wrap("connective", (op, p, inner)))


def encode(mode, ast):
    require(mode in MODES, "register")
    def visit(node, depth):
        tag = node[0]
        if tag == "q":
            require(depth < 2, "binder depth")
            word = next(k for k, v in QUANTS.items() if v == node[1])
            return [word] + ([REFS[depth]] if mode == "named" else []) + visit(node[2], depth + 1)
        if tag in OPS.values():
            word = next(k for k, v in OPS.items() if v == tag)
            return [word] + visit(node[1], depth) + visit(node[2], depth)
        if tag == "not":
            return ["no"] + visit(node[1], depth)
        require(tag in ("p", "r") and len(node) == (2 if tag == "p" else 3), "atom")
        require(all(type(i) is int and 0 <= i < depth for i in node[1:]), "unbound reference")
        return ["po" if tag == "p" else "ro"] + [
            REFS[depth - 1 - i if mode == "relative" else i] for i in node[1:]]
    return " ".join(["da"] + visit(ast, 0))


def decode(mode, message):
    require(mode in MODES and type(message) is str, "register")
    words = message.split(" ")
    require(all(words) and words[0] == "da" and len(words) <= 64, "frame")
    i = 1
    def take():
        nonlocal i
        require(i < len(words), "truncated")
        word = words[i]
        i += 1
        return word
    def visit(env):
        word = take()
        if word in QUANTS:
            require(len(env) < 2, "binder depth")
            name = take() if mode == "named" else REFS[len(env)]
            require(name in REFS and name not in env, "binder name")
            return ("q", QUANTS[word], visit(env + (name,)))
        if word in OPS:
            return (OPS[word], visit(env), visit(env))
        if word == "no":
            return ("not", visit(env))
        require(word in ("po", "ro"), "atom")
        args = []
        for _ in range(1 if word == "po" else 2):
            ref = take()
            require(ref in env if mode == "named" else ref in REFS[:len(env)], "unbound reference")
            index = env.index(ref) if mode == "named" else REFS.index(ref)
            args.append(len(env) - 1 - index if mode == "relative" else index)
        return ("p" if word == "po" else "r", *args)
    ast = visit(())
    require(i == len(words), "trailing input")
    return ast


def evaluate(ast, mask):
    require(type(mask) is int and 0 <= mask < 64, "world")
    p = {x: bool(mask & (1 << x)) for x in (0, 1)}
    r = {(x, y): bool(mask & (1 << (2 + 2*x + y))) for x, y in product((0, 1), repeat=2)}
    def visit(node, env):
        tag = node[0]
        if tag == "q":
            values = [visit(node[2], env + (v,)) for v in (0, 1)]
            return all(values) if node[1] == "forall" else any(values)
        if tag == "not":
            return not visit(node[1], env)
        if tag in ("and", "or"):
            a, b = visit(node[1], env), visit(node[2], env)
            return a and b if tag == "and" else a or b
        if tag == "p":
            return p[env[node[1]]]
        if tag == "r":
            return r[env[node[1]], env[node[2]]]
        raise ValueError("unknown node")
    return visit(ast, ())


def gold(meaning, mask):
    """Direct formulas by shape; no use of candidate trees or evaluator."""
    qx, qy, shape, args, op, neg = meaning
    def flip(value, node):
        return value != (neg == node)
    def quant(q, values):
        return sum(values) == 2 if q == "forall" else sum(values) > 0
    def combine(a, b):
        return flip(a and b if op == "and" else a or b, "connective")
    outer = []
    for x in (0, 1):
        p = flip(bool((mask >> x) & 1), "p")
        rr = [flip(bool((mask >> (2 + 2*(x, y)[args[0]] + (x, y)[args[1]])) & 1), "r")
              for y in (0, 1)]
        if shape == "prefix":
            outer.append(flip(quant(qy, [combine(p, v) for v in rr]), "inner"))
        else:
            outer.append(combine(p, flip(quant(qy, rr), "inner")))
    return quant(qx, outer)


def surface(c, mode, meaning):
    """Contract-derived templates, independent of candidate AST traversal."""
    qx, qy, shape, args, op, neg = meaning
    lex = c["vocabulary"]
    refs = lex["references"]
    def wrap(node, words):
        return ([lex["negation"]] if neg == node else []) + words
    def binder(q, depth):
        return [lex["quantifiers"][q]] + ([refs[depth]] if mode == "named" else [])
    def reference(index, depth):
        return refs[depth - 1 - index if mode == "relative" else index]
    p = wrap("p", [lex["predicates"]["p"], reference(0, 2 if shape == "prefix" else 1)])
    r = wrap("r", [lex["predicates"]["r"], *(reference(i, 2) for i in args)])
    op_word = [lex["connectives"][op]]
    if shape == "prefix":
        inner = wrap("inner", binder(qy, 1) + wrap("connective", op_word + p + r))
    else:
        inner = wrap("connective", op_word + p + wrap("inner", binder(qy, 1) + r))
    return " ".join([lex["act"]] + binder(qx, 0) + inner)


def run():
    c, digest = contract()
    p, e = c["population"], c["expected"]
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-LEXICAL-SCOPE/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-TEXT", "NONE"), "contract identity")
    require(MODES == ("named", "absolute", "relative") and all(m in c["grammar"] for m in MODES),
            "registered modes")
    rows = list(product(p["quantifiers"], p["quantifiers"], p["shapes"],
                        map(tuple, p["argument_pairs"]), p["connectives"], p["negations"]))
    require(len(rows) == len(set(rows)) == p["structures"] == e["structures"], "population")
    reports = {m: {"structures": 0, "world_cells": 0, "tokens": 0, "ascii_bytes": 0}
               for m in MODES}
    seen = {m: set() for m in MODES}
    vectors = {}
    for meaning in rows:
        ast = tree(meaning)
        decoded = {}
        for mode, stats in reports.items():
            msg = surface(c, mode, meaning)
            require(encode(mode, ast) == msg and msg not in seen[mode], "surface")
            seen[mode].add(msg)
            decoded[mode] = decode(mode, msg)
            require(decoded[mode] == ast, "structure")
            stats["structures"] += 1
            stats["tokens"] += len(msg.split())
            stats["ascii_bytes"] += len(msg.encode("ascii"))
        values = []
        for mask in range(p["worlds"]):
            truth = gold(meaning, mask)
            values.append(truth)
            for mode, stats in reports.items():
                require(evaluate(decoded[mode], mask) == truth, "truth mismatch")
                stats["world_cells"] += 1
        vectors[meaning] = tuple(values)
    hist = Counter()
    for meaning, v in vectors.items():
        qx, qy, shape, args, op, neg = meaning
        if shape == "prefix":
            other = vectors[(qx, qy, "local", args, op, neg)]
            hist[str(sum(a != b for a, b in zip(v, other, strict=True)))] += 1
    pairs = sum(hist.values())
    diagnostic = {"true_cells": sum(map(sum, vectors.values())),
                  "truth_classes": len(set(vectors.values())),
                  "shape_pairs": pairs, "pair_world_cells": pairs * p["worlds"],
                  "truth_changed": sum(int(k)*v for k, v in hist.items()),
                  "discriminated_pairs": pairs - hist["0"],
                  "pair_difference_histogram": dict(hist)}
    require(diagnostic == {k: e[k] for k in diagnostic}, "registered contrasts")
    for mode, stats in reports.items():
        require(stats == {"structures": e["structures"], "world_cells": e["world_cells"],
                          "tokens": e[mode + "_tokens"], "ascii_bytes": e[mode + "_bytes"]},
                "registered cost")
    return {"protocol": c["protocol"], "contract_sha256": digest, "contract_blob": BLOB,
            "evidence_role": c["role"], "certification_effect": c["certification_effect"],
            "candidates": reports, "contrast": diagnostic, "learning": "NOT-MEASURED",
            "audio": "NOT-MEASURED", "faults": "NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
