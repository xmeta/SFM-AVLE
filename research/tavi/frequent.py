"""Small, externally agreed prefix dictionary for Tavi Daily."""
from collections import Counter

from . import dialogue as d
from . import protected as p

SLOTS = "za zi zu ze zo va vi vu".split()


def learn(texts):
    counts = Counter()
    for text in texts:
        if d.decode(text)[0] in d.ACT:
            counts[text[:4]] += 1
    return tuple(sorted(counts, key=lambda key: (-counts[key], key))[:len(SLOTS)])


def shorten(text, table):
    d.decode(text)
    return (SLOTS[table.index(text[:4])] + text[4:]
            if text[:4] in table else text)


def expand(text, table):
    if type(text) is not str:
        raise ValueError("text expected")
    full = text
    if text[:2] in SLOTS:
        i = SLOTS.index(text[:2])
        if i >= len(table):
            raise ValueError("unused slot")
        full = table[i] + text[2:]
    if shorten(full, table) != text:
        raise ValueError("noncanonical")
    return full


def split(fold):
    return [text for i, (_, turns) in enumerate(d.exchanges())
            if i % 2 == fold for _, text in turns]


def compare(train, test):
    table = learn(train)
    original = short = 0
    for text in test:
        word = shorten(text, table)
        if expand(p.verify(p.protect(word)), table) != text:
            raise AssertionError(text)
        original += len(text)//2
        short += len(word)//2
    return table, len(test), original, short, short + len(test)


if __name__ == "__main__":
    for fold in (0, 1):
        print(fold, compare(split(fold), split(1-fold)))
