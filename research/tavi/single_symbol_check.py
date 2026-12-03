"""Single-symbol substitution census over the fixed definition protocol."""
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

from research.tavi import defined_concept as candidate

PATH = Path(__file__).resolve().with_name("single_symbol_check_contract.json")
ROOT = PATH.parents[2]
BLOB = "1d7c46bf5db90f2e254f6bf4c9e1e8546f643b49"
ALPHABET = ("da", "di", "nu", "no", "ba", "bi", "ke", "ko", "po", "so", "ro", "pu", "tu")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def contract():
    raw = PATH.read_bytes()
    require(blob(raw) == BLOB, "contract changed")
    c = json.loads(raw)
    for path, pin in c["parent_blobs"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    require(Path(candidate.__file__).resolve() == (ROOT / "research/tavi/defined_concept.py").resolve(),
            "candidate module path")
    require(tuple(c["population"]["alphabet"]) == ALPHABET, "alphabet")
    return c, sha256(raw).hexdigest()


def seal(words):
    require(bool(words) and all(w in ALPHABET for w in words), "data alphabet")
    return tuple(words) + (ALPHABET[-sum(ALPHABET.index(w) for w in words) % 13],)


def unseal(words):
    require(len(words) >= 2 and all(w in ALPHABET for w in words), "frame alphabet")
    require(sum(ALPHABET.index(w) for w in words) % 13 == 0, "checksum")
    return tuple(words[:-1])


def plain_body(d):
    q, op, direction, neg = d
    def mark(node):
        return ["no"] if node == neg else []
    return tuple(mark("whole") + [{"all": "ba", "any": "bi"}[q], {"and": "ke", "or": "ko"}[op]]
                 + mark("p") + ["po", "tu"] + mark("r") + ["ro"]
                 + (["pu", "tu"] if direction == "xy" else ["tu", "pu"]))


def definition(d):
    return ("di", "nu") + plain_body(d)


def request(t, d=None):
    q, op = t
    return ("da", {"all": "ba", "any": "bi"}[q], {"and": "ke", "or": "ko"}[op], "so", "pu") + (
        ("nu", "pu") if d is None else plain_body(d))


def ast(d, t):
    q, op, direction, neg = d
    p = ("p", 1)
    r = ("r", 0, 1) if direction == "xy" else ("r", 1, 0)
    if neg == "p":
        p = ("not", p)
    if neg == "r":
        r = ("not", r)
    body = ("q", q, (op, p, r))
    if neg == "whole":
        body = ("not", body)
    return ("q", t[0], (t[1], ("s", 0), body))


def gold(d, t, mask):
    """Direct coordinate truth formula, independent of candidate AST."""
    q, op, direction, neg = d
    outer = []
    for x in (0, 1):
        inner = []
        for y in (0, 1):
            p = bool(mask & (1 << y)) != (neg == "p")
            i = 4 + (2*x+y if direction == "xy" else 2*y+x)
            r = bool(mask & (1 << i)) != (neg == "r")
            inner.append(p and r if op == "and" else p or r)
        value = (all(inner) if q == "all" else any(inner)) != (neg == "whole")
        s = bool(mask & (1 << (2+x)))
        outer.append(s and value if t[1] == "and" else s or value)
    return all(outer) if t[0] == "all" else any(outer)


def receive(frames, reuse, checked):
    """Run actual receiver; a rejected definition leaves its state empty."""
    s = candidate.Session()
    def data(frame):
        return " ".join(unseal(frame) if checked else frame)
    if reuse:
        try:
            s.install(data(frames[0]))
        except ValueError:
            pass
        frames = frames[1:]
    result = []
    for frame in frames:
        try:
            result.append(s.request(data(frame), "reuse" if reuse else "inline"))
        except ValueError:
            result.append(None)
    return tuple(result)


def run():
    c, digest = contract()
    p = c["population"]
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-SINGLE-SYMBOL-CHECK/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-TEXT", "NONE"), "identity")
    concepts = list(product(p["quantifiers"], p["connectives"], p["orientations"], p["negations"]))
    contexts = list(product(p["quantifiers"], p["connectives"]))
    require(len(concepts) == len(set(concepts)) == p["concepts"] and
            len(contexts) == len(set(contexts)) == p["contexts"], "population")
    defs = {definition(d): d for d in concepts}
    calls = {request(t): t for t in contexts}
    inlines = {request(t, d): (d, t) for d in concepts for t in contexts}
    require((len(defs), len(calls), len(inlines)) == (32, 4, 128), "lookup census")
    asts = {(d, t): ast(d, t) for d in concepts for t in contexts}
    require(len(set(asts.values())) == 128, "AST census")
    vectors = {}
    for key, node in asts.items():
        expected = sum(1 << w for w in range(p["worlds"]) if gold(*key, w))
        actual = sum(1 << w for w in range(p["worlds"]) if candidate.evaluate(node, w))
        require(actual == expected, "candidate truth")
        vectors[node] = expected

    # Independent lookup oracle for raw messages, never invokes candidate parser.
    def expected_raw(frames, reuse):
        if reuse:
            d = defs.get(frames[0])
            return tuple(asts[d, calls[frame]] if d is not None and frame in calls else None
                         for frame in frames[1:])
        return tuple(asts[inlines[frame]] if frame in inlines else None for frame in frames)

    reports = {}
    for reuse, checked in product((False, True), repeat=2):
        mode = ("reuse" if reuse else "inline") + ("_checked" if checked else "_raw")
        row = dict.fromkeys(("messages", "tokens", "ascii_bytes", "events", "request_slots",
                             "correct", "wrong", "rejected", "truth_mismatch_cells"), 0)
        for d in concepts:
            plain = ([definition(d)] + [request(t) for t in contexts] if reuse
                     else [request(t, d) for t in contexts])
            frames = [seal(w) for w in plain] if checked else plain
            intended = tuple(asts[d, t] for t in contexts)
            require(receive(frames, reuse, checked) == intended == expected_raw(plain, reuse),
                    "clean session")
            row["messages"] += len(frames)
            row["tokens"] += sum(map(len, frames))
            row["ascii_bytes"] += sum(len(" ".join(w).encode("ascii")) for w in frames)
            for index, frame in enumerate(frames):
                for j, old in enumerate(frame):
                    for new in ALPHABET:
                        if new == old:
                            continue
                        mutated = frame[:j] + (new,) + frame[j+1:]
                        received = frames[:index] + [mutated] + frames[index+1:]
                        if checked:
                            # Independent single-substitution theorem: exactly the
                            # changed frame must fail; an absent definition blocks calls.
                            affected = set(range(4)) if reuse and index == 0 else {index - int(reuse)}
                            expected = tuple(None if i in affected else a for i, a in enumerate(intended))
                        else:
                            expected = expected_raw(received, reuse)
                        actual = receive(received, reuse, checked)
                        require(actual == expected, "fault outcome")
                        row["events"] += 1
                        row["request_slots"] += len(actual)
                        for got, want in zip(actual, intended, strict=True):
                            if got is None:
                                row["rejected"] += 1
                            elif got == want:
                                row["correct"] += 1
                            else:
                                row["wrong"] += 1
                                row["truth_mismatch_cells"] += (vectors[got] ^ vectors[want]).bit_count()
        require(row["events"] == row["tokens"] * 12 and
                row["request_slots"] == row["events"] * 4 and
                row["request_slots"] == row["correct"] + row["wrong"] + row["rejected"], "denominators")
        require(row == c["expected"][mode], "registered results: " + mode)
        reports[mode] = row
    return {"protocol": c["protocol"], "contract_blob": BLOB, "contract_sha256": digest,
            "parent_blobs": c["parent_blobs"], "evidence_role": c["role"],
            "certification_effect": c["certification_effect"], "candidates": reports,
            "verified_ast_vectors": len(vectors), "repair": "NOT-MEASURED",
            "empirical_error_probability": "NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
