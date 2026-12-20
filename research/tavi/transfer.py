"""TRANSFER-8 public diagnostic. See TRANSFER_PROTOCOL.md."""
from itertools import product
import json

from . import compact, language
from .scope_code import mul2

CV = compact.ALPHABET
MODES = ("literal", "compact", "check", "even")
SENDER = tuple(zip((5, 2, 7, 0, 6, 3, 1, 4), (-1, 1, -1, -1, 1, 1, -1, 1)))


def demos():
    columns = [v for v in product((0, 1, -1), repeat=3)
               if next((x for x in v if x), 0) == 1]
    return tuple(zip(*columns[:8]))


def infer(pairs):
    """Use only labelled examples, failing on ambiguity or inconsistency."""
    if not pairs:
        raise ValueError("no examples")
    for external, internal in pairs:
        compact.meaning_index(external)
        compact.meaning_index(internal)
    result = []
    for i in range(8):
        matches = [(j, sign) for j in range(8) for sign in (1, -1)
                   if all(y[i] == sign * x[j] for x, y in pairs)]
        if len(matches) != 1:
            raise ValueError("ambiguous or inconsistent")
        result.append(matches[0])
    if len({j for j, _ in result}) != 8:
        raise ValueError("not a permutation")
    return tuple(result)


def restore(states, learned):
    out = [0] * 8
    for value, (j, sign) in zip(states, learned):
        out[j] = value * sign
    return tuple(out)


def check(body):
    s = 0
    for i in range(0, len(body), 2):
        s = mul2(s) ^ CV.index(body[i:i+2])
    return CV[mul2(s)]


def encode(mode, states):
    if mode == "literal":
        return language.encode(states)
    if mode == "compact":
        return compact.encode(states)
    if mode == "check":
        body = compact.encode(states)
    elif mode == "even":
        index = compact.meaning_index(states)
        for width in (1, 3, 5):
            if index < 16**width:
                break
            index -= 16**width
        body = "".join(CV[(index >> (4*i)) & 15] for i in reversed(range(width)))
    else:
        raise ValueError("unknown mode")
    return body + check(body)


def decode(mode, text):
    if mode == "literal":
        return language.decode(text)
    if mode == "compact":
        return compact.decode(text)
    if type(text) is not str or len(text) not in (4, 6, 8, 10, 12):
        raise ValueError("bad length")
    body = text[:-2]
    if check(body) != text[-2:]:
        raise ValueError("check failed")
    if mode == "check":
        return compact.decode(body)
    if mode != "even" or len(text) % 4:
        raise ValueError("bad mode or width")
    rank = 0
    for i in range(0, len(body), 2):
        rank = 16 * rank + CV.index(body[i:i+2])
    return compact.from_index(rank + sum(16**w for w in range(1, len(body)//2, 2)))


def mutations(text):
    for i in range(0, len(text), 2):
        a, b = text[i:i+2], text[i+2:i+4]
        for cv in CV:
            if cv != a:
                yield "replace", text[:i] + cv + text[i+2:]
        yield "delete", text[:i] + text[i+2:]
        if b and a != b:
            yield "swap", text[:i] + b + a + text[i+4:]


def panel(mode, noise=True, codec=None):
    if codec is None:
        write = lambda x: encode(mode, x)
        read = lambda s: decode(mode, s)
    else:
        write, read = codec
    def send(x):
        return write(tuple(sign * x[j] for j, sign in SENDER))

    examples = demos()
    learned = infer([(x, read(send(x))) for x in examples])
    counts = {k: dict(trials=0, rejected=0, wrong=0) for k in ("replace", "delete", "swap")}
    held = total = 0
    for x in product((0, 1, -1), repeat=8):
        if not any(x):
            continue
        text = send(x)
        if restore(read(text), learned) != x:
            raise AssertionError((mode, x))
        total += len(text) // 2
        held += x not in examples
        if not noise:
            continue
        for key, damaged in mutations(text):
            row = counts[key]
            row["trials"] += 1
            try:
                received = read(damaged)
            except ValueError:
                row["rejected"] += 1
            else:
                row["wrong"] += restore(received, learned) != x
    return dict(held=held, syllables=total, demo_syllables=sum(len(send(x))//2 for x in examples),
                noise=counts if noise else None)


if __name__ == "__main__":
    print(json.dumps({m: panel(m) for m in MODES}, indent=2))
