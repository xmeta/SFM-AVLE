"""Optional two-person Tavi Daily handover profile; not a scored contract."""
from dataclasses import dataclass

from research.tavi.dialogue import ACT, HEAD


_ACTS = ("request", "promise")
_PREFIX = {ACT[act] + HEAD["hand"]: act for act in _ACTS}
_PERSON = {"mo": "speaker", "me": "listener"}


def _participant(value):
    if type(value) is not str or value not in ("A", "B"):
        raise ValueError("expected participant A or B")
    return value


@dataclass(frozen=True)
class Frame:
    speaker: str
    listener: str

    def __post_init__(self):
        if _participant(self.speaker) == _participant(self.listener):
            raise ValueError("speaker and listener must be distinct")


@dataclass(frozen=True)
class Handover:
    act: str
    giver: str
    recipient: str


def _give(frame, act):
    if type(frame) is not Frame:
        raise ValueError("explicit turn frame required")
    if type(act) is not str or act not in _ACTS:
        raise ValueError("unsupported handover act")
    return frame.listener if act == "request" else frame.speaker


def encode(frame, act, recipient):
    """Render a resolved recipient relative to this specific turn."""
    giver = _give(frame, act)
    if _participant(recipient) == giver:
        raise ValueError("handover requires distinct giver and recipient")
    return ACT[act] + HEAD["hand"] + ("mo" if recipient == frame.speaker else "me")


def decode(frame, text):
    """Resolve a handover without guessing the frame or borrowing another turn."""
    if type(text) is not str or len(text) != 6:
        raise ValueError("expected one three-syllable handover")
    try:
        act = _PREFIX[text[:4]]
        role = _PERSON[text[4:]]
    except KeyError as exc:
        raise ValueError("not a personal handover") from exc
    giver = _give(frame, act)
    recipient = getattr(frame, role)
    if recipient == giver:
        raise ValueError("handover requires distinct giver and recipient")
    return Handover(act, giver, recipient)
