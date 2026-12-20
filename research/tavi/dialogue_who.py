"""Optional Tavi Daily 'who receives it?' development profile."""
from research.tavi import dialogue


_RECIPIENT_QUESTION = dialogue.ACT["ask"] + dialogue.HEAD["hand"]
_RECIPIENT_ROLES = ("guide", "recorder")


def question():
    """Ask for the role of the recipient, not for yes/no confirmation."""
    return _RECIPIENT_QUESTION


def answer(role):
    """Build an answer when the respondent knows the shared role."""
    if type(role) is not str or role not in _RECIPIENT_ROLES:
        raise ValueError("answer requires a named recipient role")
    return dialogue.encode("report", "hand", role)


def resolve(prompt, reply, *, asker, respondent):
    """Recover the named role from an answer in a single explicit two-person exchange."""
    if (type(asker) is not str or type(respondent) is not str
            or asker not in ("A", "B") or respondent not in ("A", "B")
            or asker == respondent):
        raise ValueError("question and answer require distinct participants A/B")
    if type(prompt) is not str or prompt != question():
        raise ValueError("not the open recipient question")
    meaning = dialogue.decode(reply)
    if len(meaning) != 3 or meaning[:2] != ("report", "hand") or meaning[2] not in _RECIPIENT_ROLES:
        raise ValueError("reply does not name a recipient role")
    return meaning[2]
