"""Public exact-recovery and substitution diagnostics. No normative score."""
from collections import Counter
from itertools import product
import json

from . import numbers, number_tasks
from .concepts import scope

OPS = dict(zip(("+", "-", "*", "/", "=", "!=", "<", "<=", ">", ">=",
                "size", "exact", "min", "max"), "la li lu le za zi zu ze zo lo ha hi hu he".split()))
NAMES = {v: k for k, v in OPS.items()}
ALPHABET = tuple(c + v for c in "bg" for v in "aiue") + tuple(NAMES)


def encode(tree):
    if type(tree) is int:
        return numbers.literal(tree)
    return OPS[tree[0]] + "".join(encode(child) for child in tree[1:])


def decode(text):
    """Recover syntax without consulting a world, answer, or task list."""
    if type(text) is not str or not 2 <= len(text) <= 256 or len(text) % 2:
        raise ValueError("length")
    tokens = iter(text[i:i+2] for i in range(0, len(text), 2))

    def read():
        token = next(tokens, "")
        if token in NAMES:
            op = NAMES[token]
            if op == "size":
                return (op,)
            if op in ("exact", "min", "max"):
                return (op, read())
            return (op, read(), read())
        if token == "ba":
            raise ValueError("leading zero")
        n = 0
        while token and token[0] in "bg":
            n = 4 * n + "aiue".index(token[1])
            if token[0] == "g":
                return n
            token = next(tokens, "")
        raise ValueError("digit")

    tree = read()
    if next(tokens, None) is not None:
        raise ValueError("trailing")
    return tree


def protect(text):
    return text + ALPHABET[sum(ALPHABET.index(text[i:i+2])
                               for i in range(0, len(text), 2)) % len(ALPHABET)]


def receive(text, members, checked):
    if checked:
        if protect(text[:-2]) != text:
            raise ValueError("check")
        text = text[:-2]
    tree = decode(text)
    return tree, numbers.evaluate(text, members)


def measure(row, text, expected, receiver, alphabet):
    tree, value = receiver(text)
    if tree != expected[0] or type(value) is not type(expected[1]) or value != expected[1]:
        raise AssertionError((text, expected, tree, value))
    row["recovered"] += 1
    row["bytes"] += len(text.encode())
    row["syllables"] += len(text) // 2
    row["max"] = max(row["max"], len(text) // 2)
    for i in range(0, len(text), 2):
        for cv in alphabet:
            if cv == text[i:i+2]:
                continue
            row["mutations"] += 1
            try:
                changed, answer = receiver(text[:i] + cv + text[i+2:])
            except ValueError:
                row["rejected"] += 1
                continue
            if changed != tree:
                row["silent_tree_change"] += 1
            if type(answer) is not type(value) or answer != value:
                row["silent_answer_change"] += 1


def shared_counts(rows):
    """Three rows, one column. Each receiver sees the same status vector and target."""
    for states in product((True, False, None), repeat=3):
        for target in (True, False, None):
            members = tuple(v is target for v in states)
            table = [[scope.Cell(v, None, None)] for v in members]
            for outer, tree in (("all_rows", ("exact", 3)), ("some_rows", ("min", 1))):
                answer = all(members) if outer == "all_rows" else any(members)
                clause = scope.Clause(outer, "some_cols", "reported", "yes")
                measure(rows.setdefault("shared/scope", Counter()), scope.pack(clause),
                        (clause, answer),
                        lambda s: (scope.unpack(s), scope.evaluate(s, table, compact=True)),
                        scope.COMPACT)
                for checked in (False, True):
                    text = encode(tree)
                    key = "shared/checked" if checked else "shared/number"
                    measure(rows.setdefault(key, Counter()), protect(text) if checked else text,
                            (tree, answer), lambda s: receive(s, members, checked), ALPHABET)


def report():
    rows = {}
    for checked in (False, True):
        name = "checked" if checked else "number"
        for tree, members, answer in number_tasks.cases():
            group = ("literal" if type(tree) is int else "count" if len(tree) < 3
                     else "arithmetic" if tree[0] in "+-*/" else "comparison")
            text = encode(tree)
            measure(rows.setdefault(name + "/" + group, Counter()),
                    protect(text) if checked else text, (tree, answer),
                    lambda s: receive(s, members, checked), ALPHABET)
    for compact in (False, True):
        row = rows["scope/compact" if compact else "scope/long"] = Counter()
        decoder = scope.unpack if compact else scope.decode
        for a, b, f, m in product(scope.BINDERS, scope.BINDERS, scope.FIELDS, scope.MODES):
            if a.endswith("rows") == b.endswith("rows"):
                continue
            clause = scope.Clause(a, b, f, m)
            text = scope.pack(clause) if compact else scope.encode(clause)
            measure(row, text, (clause, None), lambda s: (decoder(s), None), scope.COMPACT)
    shared_counts(rows)
    return rows


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
