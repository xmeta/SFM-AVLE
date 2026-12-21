"""Experimental loss-detecting CV spelling of a whole addressed text turn."""
from . import group_requests
from .protected import SHORT
from .semantic import analyze
from .unified import parse, render

# A session is 1..32 printable ASCII characters. Endpoints are distinct A..Z.
# LF cannot occur literally in canonical Unified or in the routing fields.
LIMIT = 2 * (32 + 5 + 4 * 8710) + 2


def _checks(digits):
    total = sum(digits)
    weighted = sum(i * d for i, d in enumerate(digits))
    last = (len(digits) * total - weighted) % 16
    return [(-total - last) % 16, last]


def spell(session, speaker, listener, text):
    if (type(session) is not str or not 1 <= len(session) <= 32
            or not all("!" <= c <= "~" for c in session)
            or not group_requests._id(speaker) or not group_requests._id(listener)
            or speaker == listener or type(text) is not str):
        raise ValueError("invalid session or turn")
    body = group_requests._read(text)[2] if text.startswith("vo ") else text
    if render(parse(body)) != body:
        raise ValueError("canonical Unified spelling required")
    analyze(body)
    data = "\n".join((session, speaker, listener, text)).encode("utf8")
    digits = [int(c, 16) for c in data.hex()]
    return "".join(SHORT[d] for d in digits + _checks(digits))


def hear(frame, *, session):
    """Decode one externally delimited turn and require the expected session."""
    if type(frame) is not str or not 4 <= len(frame) <= 2 * LIMIT or len(frame) % 4:
        raise ValueError("invalid frame length")
    digits = [SHORT.index(frame[i:i+2]) for i in range(0, len(frame), 2)]
    if _checks(digits[:-2]) != digits[-2:]:
        raise ValueError("damaged frame")
    raw = bytes(16*a+b for a, b in zip(digits[:-2:2], digits[1:-2:2]))
    name, speaker, listener, text = raw.decode("utf8").split("\n", 3)
    if type(session) is not str or name != session or spell(name, speaker, listener, text) != frame:
        raise ValueError("wrong session or noncanonical frame")
    return speaker, listener, text
