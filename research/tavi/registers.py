"""Explicit embedded syntax. No evaluation or implicit mode guessing."""
from . import language, dialogue, echo_refer, compact, protected
from .concepts import scope, binding, chain, join, context


def number(text):
    # Structural subset shared with Number 0.1. No world or arithmetic evaluation.
    if not 2 <= len(text) <= 256 or len(text) % 2:
        raise ValueError("number length")
    tokens = iter(text[i:i+2] for i in range(0, len(text), 2))
    binary = dict(zip("la li lu le za zi zu ze zo lo".split(), "+ - * / = != < <= > >=".split()))
    unary = {"hi": "exact", "hu": "min", "he": "max"}

    def read():
        cv = next(tokens, "")
        if cv in binary:
            return (binary[cv], read(), read())
        if cv in unary:
            return (unary[cv], read())
        if cv == "ha":
            return ("size",)
        if cv == "ba":
            raise ValueError("leading zero")
        n = 0
        while cv and cv[0] in "bg":
            n = n*4 + "aiue".index(cv[1])
            if cv[0] == "g":
                return n
            cv = next(tokens, "")
        raise ValueError("unterminated number")

    result = read()
    if next(tokens, None) is not None:
        raise ValueError("trailing number data")
    return result


READ = {"compact": compact.decode, "checked16": protected.decode,
        "checked40": lambda s: protected.decode(s, wide=True),
        "join": join.unpack, "context": context.unpack,
        "scope": scope.decode, "binding": binding.unpack,
        "chain": lambda s: chain.unpack(tuple(s.split(" "))),
        "physical": language.decode, "daily": dialogue.decode,
        "number": number, "refer": echo_refer.decode}


def decode(tag, payload):
    if tag not in READ or type(payload) is not str or not payload.isascii():
        raise ValueError("unknown format or invalid payload")
    try:
        return READ[tag](payload)
    except (IndexError, KeyError, RecursionError, StopIteration) as error:
        raise ValueError("malformed embedded data") from error
