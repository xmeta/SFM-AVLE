"""Public development diagnostics only. Run with python -m research.tavi.baseline310."""
from collections import Counter
from itertools import product
import json

from . import common_panel, compact, language

CV = tuple(c + v for c in "ktpmnsrf" for v in "ai")


def surface(vector, wire):
    if not wire:
        return "".join(c + ("a" if x == 1 else "i")
                       for c, x in zip("ktpmnsrf", vector) if x)
    rank = sum((x % 3) * 3**i for i, x in enumerate(vector))
    word = ""
    while rank:
        rank, digit = divmod(rank - 1, 16)
        word = CV[digit] + word
    return word


def measure(wire):
    codec = compact if wire else language
    gold = {surface(v, wire): v for v in product((0, 1, -1), repeat=8) if any(v)}
    if len(gold) != 6560:
        raise ValueError("non-bijective fixture")
    bad = {"".join(t) for n in range(5) for t in product(CV, repeat=n)} - gold.keys()
    bad.update(s[:-1] for s in gold)
    bad.update(s + "ka"*9 for s in gold)
    counts = Counter(positive=len(gold), negative=len(bad))
    for s in bad:
        try:
            codec.decode(s)
        except ValueError:
            counts["rejected"] += 1
    worlds = list(product((False, True), repeat=8))
    for s, v in gold.items():
        parsed = codec.decode(s)
        counts["parsed"] += 1
        counts["roundtrip"] += codec.decode(codec.encode(parsed)) == parsed
        counts["semantic"] += parsed == v
        counts["known"] += codec.decode(codec.encode(v)) == v
        counts["syllables"] += len(s)//2
        for i in range(0, len(s), 2):
            for cv in CV:
                if cv == s[i:i+2]:
                    continue
                counts["substitutions"] += 1
                try:
                    changed = codec.decode(s[:i] + cv + s[i+2:])
                except ValueError:
                    continue
                counts["silent_change"] += changed != v
        if not wire:
            for world in worlds:
                expected = all(x == 0 or x == 2*b-1 for x, b in zip(v, world))
                actual = language.interpret("da duku " + s, {"duku": world})
                counts["truth_cases"] += 1
                counts["truth_correct"] += actual == ("assert", expected)
    return counts


if __name__ == "__main__":
    result = {"core": measure(False), "compact": measure(True),
              "panel": common_panel.report(), "DAILY": None, "CLQI-3": None}
    print(json.dumps(result, indent=2, sort_keys=True))
