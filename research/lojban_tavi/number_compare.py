"""Run the two frozen numeric fragments, retaining failures in the denominator."""
from collections import Counter
from fractions import Fraction
import json
import operator
import platform
from statistics import median
from time import perf_counter_ns

from ..tavi import common_panel, number_tasks
from . import number_fragment

BINARY = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv,
          "=": operator.eq, "!=": operator.ne, "<": operator.lt, ">": operator.gt,
          "<=": operator.le, ">=": operator.ge}


def evaluate(tree, members):
    if type(tree) is int:
        return Fraction(tree)
    op = tree[0]
    if op in BINARY:
        return BINARY[op](Fraction(tree[1]), Fraction(tree[2]))
    count = sum(members)
    if op == "size":
        return Fraction(count)
    return {"exact": operator.eq, "min": operator.ge, "max": operator.le}[op](count, tree[1])


def group(tree):
    if type(tree) is int:
        return "literal"
    if len(tree) < 3:
        return "count"
    return "arithmetic" if tree[0] in ("+", "-", "*", "/") else "comparison"


def timed(action):
    action()
    samples = []
    for _ in range(7):
        start = perf_counter_ns()
        result = action()
        samples.append(perf_counter_ns() - start)
        del result
    return median(samples)


def compare(clock=False):
    rows = {}
    for name in ("tavi", "lojban"):
        rows[name] = {k: Counter(cases=0, success=0, unsupported=0, rejected=0, wrong=0)
                      for k in ("literal", "arithmetic", "comparison", "count")}
    codecs = {"tavi": common_panel, "lojban": number_fragment}
    texts = {k: [] for k in codecs}
    decoded = {k: [] for k in codecs}
    for tree, members, gold in number_tasks.cases():
        category = group(tree)
        common = {}
        for name, codec in codecs.items():
            row = rows[name][category]
            row["cases"] += 1
            try:
                text = codec.encode(tree)
            except (ValueError, KeyError):
                row["unsupported"] += 1
                continue
            try:
                recovered = codec.decode(text)
                answer = evaluate(recovered, members)
            except (ValueError, ZeroDivisionError, KeyError):
                row["rejected"] += 1
                continue
            if recovered != tree or type(answer) is not type(gold) or answer != gold:
                row["wrong"] += 1
                continue
            row["success"] += 1
            common[name] = text, recovered
        if len(common) != len(codecs):
            continue
        for name, (text, recovered) in common.items():
            row = rows[name][category]
            length = number_fragment.syllables(text) if name == "lojban" else len(text) // 2
            row["common"] += 1
            row["syllables"] += length
            row["max"] = max(row["max"], length)
            row["bytes"] += len(text.encode("utf8"))
            texts[name].append(text)
            decoded[name].append((recovered, members))
    if clock:
        for name, codec in codecs.items():
            rows[name]["median_ns"] = {
                "parse": timed(lambda: [codec.decode(s) for s in texts[name]]),
                "evaluate": timed(lambda: [evaluate(t, m) for t, m in decoded[name]])}
        rows["runtime"] = [platform.python_version(), platform.platform(), platform.machine()]
    return rows


if __name__ == "__main__":
    print(json.dumps(compare(clock=True), indent=2))
