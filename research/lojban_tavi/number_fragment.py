"""Canonical CLL-based subset for NUMBER-DEV-1, not a general Lojban parser."""

DIGITS = "no pa re ci vo mu xa ze bi so".split()
ARITH = {"+": "su'i", "-": "vu'u", "*": "pi'i", "/": "fe'i"}
CMP = {"=": "du", "!=": "na du", "<": "mleca", "<=": "dubjavme'a",
       ">": "zmadu", ">=": "dubjavmau"}
QUANT = {"exact": "", "min": "su'o", "max": "su'e"}
REVERSE = {word: op for op, word in {**ARITH, **CMP}.items()}
EXTRA = {"li": 1, "na": 1, "du": 1, "mleca": 2, "zmadu": 2,
         "dubjavme'a": 4, "dubjavmau": 3, "da": 1, "broda": 2, "xo": 1,
         **{word: 2 for word in ARITH.values()}}


def numeral(n):
    if type(n) is not int or not 0 <= n <= 15:
        raise ValueError("outside numeric fragment")
    return "".join(DIGITS[int(d)] for d in str(n))


def integer(word):
    if len(word) not in (2, 4):
        raise ValueError("digit length")
    n = 0
    for i in range(0, len(word), 2):
        n = 10 * n + DIGITS.index(word[i:i+2])
    if numeral(n) != word:
        raise ValueError("noncanonical")
    return n


def encode(tree):
    if type(tree) is int:
        return numeral(tree)
    if tree == ("size",):
        return "xo da broda"
    op = tree[0]
    if op in QUANT:
        return QUANT[op] + numeral(tree[1]) + " da broda"
    a, b = map(numeral, tree[1:])
    if op in ARITH:
        return f"{a} {ARITH[op]} {b}"
    return f"li {a} {CMP[op]} li {b}"


def decode(text):
    words = text.split(" ")
    if len(words) == 1:
        return integer(text)
    if len(words) == 3 and words[1:] == ["da", "broda"]:
        q = words[0]
        if q == "xo":
            return ("size",)
        for op in ("min", "max", "exact"):
            prefix = QUANT[op]
            if q.startswith(prefix):
                return op, integer(q[len(prefix):])
    if len(words) == 3 and words[1] in ARITH.values():
        return REVERSE[words[1]], integer(words[0]), integer(words[2])
    if len(words) in (5, 6) and words[0] == words[-2] == "li":
        pred = " ".join(words[2:-2])
        if pred in CMP.values():
            return REVERSE[pred], integer(words[1]), integer(words[-1])
    raise ValueError("outside fragment")


def syllables(text):
    """Only call on generated forms. Numeric prefixes su'o/su'e have two nuclei."""
    return sum(EXTRA[w] if w in EXTRA else len(w) // 2 for w in text.split(" "))
