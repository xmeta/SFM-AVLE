"""Tavi Unified 0.2. One explicitly marked prefix tree per text turn."""
from dataclasses import dataclass
from datetime import date, time
import json
import sys
import unicodedata

from .concepts.binding import ROOTS
from .everyday import LEXICON
from . import registers

TAGS = {"za": "name", "zi": "loan", "xa": "scope", "xi": "binding",
        "xe": "chain", "xo": "physical", "zu": "daily", "xu": "number",
        "ze": "refer", "vo": "join", "zo": "context",
        "vi": "compact", "ve": "checked16", "vu": "checked40"}
WORDS = {root["form"]: (name, root["arity"]) for name, root in ROOTS.items()}
if (set(WORDS) | set(TAGS) | {"va"}).intersection(LEXICON):
    raise RuntimeError("ambiguous vocabulary")
WORDS.update({key: (name, arity) for key, (name, arity, _) in LEXICON.items()})


@dataclass(frozen=True)
class Node:
    form: str
    children: tuple = ()
    payload: str | None = None

    def meaning(self):
        if self.form in TAGS:
            tag = TAGS[self.form]
            value = self.payload if tag in ("name", "loan") else registers.decode(tag, self.payload)
            return (tag, value)
        return (WORDS[self.form][0], *(child.meaning() for child in self.children))


def parse(text):
    if type(text) is not str or len(text) > 8192 or not text.startswith("va "):
        raise ValueError("expected va and one expression")
    pos = 2
    decoder = json.JSONDecoder()

    def read(depth):
        nonlocal pos
        if depth > 48 or text[pos:pos+1] != " ":
            raise ValueError("expected an argument or exceeded depth")
        pos += 1
        end = text.find(" ", pos)
        end = len(text) if end < 0 else end
        form = text[pos:end]
        pos = end
        if form in TAGS:
            if text[pos:pos+2] != ' "':
                raise ValueError("expected quoted data")
            data, pos = decoder.raw_decode(text, pos+1)
            if (not data.strip() or len(data) > 2048 or
                    any(unicodedata.category(c).startswith("C") for c in data)):
                raise ValueError("invalid quoted data")
            node = Node(form, payload=data)
            node.meaning()  # Validate the nested grammar before accepting its frame.
            return node, ()
        if form not in WORDS:
            raise ValueError("unknown word: " + form)
        parts = [read(depth+1) for _ in range(WORDS[form][1])]
        gaps = tuple(index for _, refs in parts for index in refs)
        if form == "re":
            gaps = (0,)
        if form == "ru":
            if parts[0][0].form not in ("ru", "re"):
                raise ValueError("ru must prefix a relative reference")
            gaps = (gaps[0]+1,)
        if form in ("data", "tima"):
            numbers = [child.meaning()[1] for child, _ in parts if child.form == "xu"]
            if len(numbers) != len(parts) or any(type(n) is not int or n > 9999 for n in numbers):
                raise ValueError("date and clock require integer literals")
            (date if form == "data" else time)(*numbers)
        if form in ("da", "di") and parts[0][1]:
            raise ValueError("modifier cannot capture a relative gap")
        if form == "ri":
            if parts[1][1].count(0) < 1:
                raise ValueError("relative clause requires at least one local gap")
            gaps = parts[0][1] + tuple(i-1 for i in parts[1][1] if i)
        return Node(form, tuple(child for child, _ in parts)), gaps

    tree, gaps = read(0)
    if pos != len(text) or gaps:
        raise ValueError("extra input or unbound gap")
    return tree


def render(tree):
    def tokens(node, depth):
        if depth > 48:
            raise ValueError("exceeded depth")
        yield node.form
        if node.payload is not None:
            yield json.dumps(node.payload, ensure_ascii=False)
        for child in node.children:
            yield from tokens(child, depth+1)

    text = "va " + " ".join(tokens(tree, 0))
    if parse(text) != tree:
        raise ValueError("invalid tree")
    return text


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            turn = parse(line.rstrip("\r\n"))
            print(render(turn), "=>", turn.meaning())
        except ValueError as error:
            print("INVALID", error)
