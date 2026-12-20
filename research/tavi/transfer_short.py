"""Post-panel candidate. Keep 2/4 syllables and screen the 5-syllable tail."""
from functools import lru_cache
from itertools import product
from types import MappingProxyType

from . import compact, transfer

START = 16 + 16**3


@lru_cache(maxsize=1)
def tail():
    words = []
    for digits in product(compact.ALPHABET, repeat=4):
        body = "".join(digits)
        word = body + transfer.check(body)
        for i in range(0, 10, 2):
            shorter = word[:i] + word[i+2:]
            if transfer.check(shorter[:-2]) == shorter[-2:]:
                break
        else:
            words.append(word)
            if len(words) == 3**8 - 1 - START:
                return tuple(words), MappingProxyType({w: START+i for i, w in enumerate(words)})
    raise RuntimeError("insufficient deletion-safe words")


def encode(states):
    rank = compact.meaning_index(states)
    if rank < START:
        return transfer.encode("even", states)
    return tail()[0][rank - START]


def decode(text):
    if type(text) is not str or len(text) not in (4, 8, 10):
        raise ValueError("invalid length")
    if len(text) != 10:
        return transfer.decode("even", text)
    rank = tail()[1].get(text)
    if rank is None:
        raise ValueError("unassigned tail")
    return compact.from_index(rank)


if __name__ == "__main__":
    import json
    print(json.dumps(transfer.panel("short", codec=(encode, decode)), indent=2))
