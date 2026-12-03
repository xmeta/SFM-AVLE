"""Session-local unary definitions: finite formal research comparison."""
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

PATH = Path(__file__).resolve().with_name("defined_concept_contract.json")
BLOB = "a78ae72633bba5bed0ef654475400401c2c835cd"
Q = {"ba": "all", "bi": "any"}
OP = {"ke": "and", "ko": "or"}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def contract():
    raw = PATH.read_bytes()
    require(sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest() == BLOB,
            "contract changed")
    return json.loads(raw), sha256(raw).hexdigest()


def parse_body(words):
    """A body has a free parameter pu and a freshly bound tu."""
    i = 0
    neg = "none"

    def take():
        nonlocal i
        require(i < len(words), "truncated body")
        word = words[i]
        i += 1
        return word

    def marker(node):
        nonlocal neg, i
        if i < len(words) and words[i] == "no":
            require(neg == "none", "multiple negations")
            neg = node
            i += 1

    marker("whole")
    q, op = take(), take()
    require(q in Q and op in OP, "body operator")
    marker("p")
    require((take(), take()) == ("po", "tu"), "unary argument")
    marker("r")
    require(take() == "ro", "binary predicate")
    refs = take(), take()
    require(refs in (("pu", "tu"), ("tu", "pu")), "binary arguments")
    require(i == len(words), "trailing body")
    p = ("p", 1)
    rel = ("r", *(0 if ref == "pu" else 1 for ref in refs))
    if neg == "p":
        p = ("not", p)
    if neg == "r":
        rel = ("not", rel)
    body = ("q", Q[q], (OP[op], p, rel))
    return ("not", body) if neg == "whole" else body


def split(message):
    require(type(message) is str, "message")
    words = message.split(" ")
    require(all(words), "spacing")
    return words


class Session:
    """Only one immutable definition; no implicit global registry."""
    def __init__(self):
        self._definition = None

    def install(self, message):
        words = split(message)
        require(self._definition is None, "already defined")
        require(words[:2] == ["di", "nu"], "definition header")
        self._definition = parse_body(words[2:])
        return self._definition

    def request(self, message, mode):
        require(mode in ("inline", "reuse"), "mode")
        words = split(message)
        require(len(words) >= 5 and words[0] == "da"
                and words[1] in Q and words[2] in OP
                and words[3:5] == ["so", "pu"], "request header")
        if mode == "reuse":
            require(words[5:] == ["nu", "pu"], "concept call")
            require(self._definition is not None, "undefined concept")
            body = self._definition
        else:
            body = parse_body(words[5:])
        return ("q", Q[words[1]], (OP[words[2]], ("s", 0), body))


def evaluate(ast, mask, env=()):
    require(type(mask) is int and 0 <= mask < 256, "world")
    tag = ast[0]
    if tag == "q":
        vals = [evaluate(ast[2], mask, env + (x,)) for x in (0, 1)]
        return all(vals) if ast[1] == "all" else any(vals)
    if tag == "not":
        return not evaluate(ast[1], mask, env)
    if tag in ("and", "or"):
        a, b = (evaluate(node, mask, env) for node in ast[1:])
        return a and b if tag == "and" else a or b
    if tag == "p":
        return bool(mask & (1 << env[ast[1]]))
    if tag == "s":
        return bool(mask & (1 << (2 + env[ast[1]])))
    if tag == "r":
        return bool(mask & (1 << (4 + 2*env[ast[1]] + env[ast[2]])))
    raise ValueError("node")


def gold(concept, mask, x):
    """Independent coordinate formula for a unary concept."""
    q, op, orientation, neg = concept
    values = []
    for y in (0, 1):
        p = bool((mask >> y) & 1) != (neg == "p")
        j = 4 + (2*x+y if orientation == "xy" else 2*y+x)
        r = bool((mask >> j) & 1) != (neg == "r")
        values.append(p and r if op == "and" else p or r)
    result = sum(values) == 2 if q == "all" else sum(values) > 0
    return result != (neg == "whole")


def gold_request(concept, context, mask):
    q, op = context
    vals = []
    for x in (0, 1):
        a, b = bool((mask >> (2+x)) & 1), gold(concept, mask, x)
        vals.append(a and b if op == "and" else a or b)
    return sum(vals) == 2 if q == "all" else sum(vals) > 0


def surface(c, concept, context=None, mode="definition"):
    """Registered vocabulary and direct templates, not parser tables."""
    q, op, orientation, neg = concept
    v = c["vocabulary"]
    x, y = v["references"]
    def mark(node):
        return [v["not"]] if neg == node else []
    body = (mark("whole") + [v["quantifiers"][q], v["connectives"][op]]
            + mark("p") + [v["predicates"]["p"], y] + mark("r")
            + [v["predicates"]["r"]] + ([x, y] if orientation == "xy" else [y, x]))
    if mode == "definition":
        return " ".join([v["define"], v["name"]] + body)
    oq, oo = context
    prefix = [v["assert"], v["quantifiers"][oq], v["connectives"][oo], v["predicates"]["s"], x]
    return " ".join(prefix + (body if mode == "inline" else [v["name"], x]))


def expected_ast(concept):
    """Independent normalized structural gold."""
    q, op, orientation, neg = concept
    p = ("p", 1)
    r = ("r", 0, 1) if orientation == "xy" else ("r", 1, 0)
    p = ("not", p) if neg == "p" else p
    r = ("not", r) if neg == "r" else r
    node = ("q", q, (op, p, r))
    return ("not", node) if neg == "whole" else node


def run():
    c, digest = contract()
    p, e = c["population"], c["expected"]
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-DEFINED-CONCEPT/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-TEXT", "NONE"), "identity")
    concepts = list(product(p["quantifiers"], p["connectives"], p["orientations"], p["negations"]))
    contexts = list(product(p["quantifiers"], p["connectives"]))
    require(len(concepts) == len(set(concepts)) == p["concepts"] and
            len(contexts) == len(set(contexts)) == p["contexts"], "population")
    reports = {m: {"messages": 0, "tokens": 0, "ascii_bytes": 0} for m in ("inline", "reuse")}
    def charge(mode, message):
        row = reports[mode]
        row["messages"] += 1
        row["tokens"] += len(message.split())
        row["ascii_bytes"] += len(message.encode("ascii"))
    concept_vectors, request_vectors = set(), set()
    concept_cells = request_cells = true = 0
    definitions = set()
    inline_messages = set()
    for concept in concepts:
        session = Session()
        definition = surface(c, concept)
        require(definition not in definitions, "definition collision")
        definitions.add(definition)
        body = session.install(definition)
        require(body == expected_ast(concept), "definition structure")
        charge("reuse", definition)
        vector = []
        for mask in range(p["worlds"]):
            for x in p["domain"]:
                expected = gold(concept, mask, x)
                require(evaluate(body, mask, (x,)) == expected, "concept truth")
                vector.append(expected)
                concept_cells += 1
        concept_vectors.add(tuple(vector))
        for context in contexts:
            a = surface(c, concept, context, "inline")
            b = surface(c, concept, context, "reuse")
            require(a not in inline_messages, "inline collision")
            inline_messages.add(a)
            charge("inline", a)
            charge("reuse", b)
            ast = ("q", context[0], (context[1], ("s", 0), expected_ast(concept)))
            aa, bb = session.request(a, "inline"), session.request(b, "reuse")
            require(aa == bb == ast, "request structure")
            # Exact break-even with the same request repeated; costs do not depend on context.
            for unit in (lambda s: len(s.split()), lambda s: len(s.encode("ascii"))):
                saving = unit(a) - unit(b)
                require(saving > 0 and saving <= unit(definition) < 2*saving, "break-even")
            values = []
            for mask in range(p["worlds"]):
                expected = gold_request(concept, context, mask)
                require(evaluate(aa, mask) == evaluate(bb, mask) == expected, "request truth")
                values.append(expected)
                true += expected
                request_cells += 1
            request_vectors.add(tuple(values))
    diag = {"concepts": len(concepts), "requests": len(inline_messages),
            "world_cells": request_cells, "concept_cells": concept_cells,
            "distinct_concept_vectors": len(concept_vectors), "distinct_request_vectors": len(request_vectors),
            "true_request_cells": true, "break_even_uses": 2}
    require(diag == {k: e[k] for k in diag} and reports == {m: e[m] for m in reports}, "registered results")
    return {"protocol": c["protocol"], "contract_blob": BLOB, "contract_sha256": digest,
            "evidence_role": c["role"], "certification_effect": c["certification_effect"],
            "diagnostics": diag, "candidates": reports, "learning": "NOT-MEASURED",
            "audio": "NOT-MEASURED", "faults": "NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
