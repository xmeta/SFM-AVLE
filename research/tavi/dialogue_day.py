"""Optional Tavi Daily question about the shared meeting's calendar day."""
from datetime import datetime, timedelta, timezone

from research.tavi import dialogue


_HEAD = "ha"
_DAY_MARKS = {"today": ("pe", 0), "tomorrow": ("pi", 1)}
_REPORT = {dialogue.ACT["report"] + _HEAD + mark: offset
           for mark, offset in _DAY_MARKS.values()}


def question():
    """Ask for a calendar day, not for a clock time or a meeting commitment."""
    return dialogue.ACT["ask"] + _HEAD


def answer(day):
    """Render a known day relative to the respondent's own turn."""
    if type(day) is not str or day not in _DAY_MARKS:
        raise ValueError("expected today or tomorrow")
    return dialogue.ACT["report"] + _HEAD + _DAY_MARKS[day][0]


def resolve(prompt, reply, *, spoken_at):
    """Resolve using the reply's explicitly framed local date and UTC offset.

    Only fixed-offset datetime (including UTC) is supported. No system clock,
    time zone database, participant's earlier date or DST inference is used.
    """
    if type(prompt) is not str or prompt != question():
        raise ValueError("not the open meeting-day question")
    if type(reply) is not str or reply not in _REPORT:
        raise ValueError("not a supported meeting-day answer")
    if type(spoken_at) is not datetime or type(spoken_at.tzinfo) is not timezone:
        raise ValueError("reply requires its date and explicit fixed UTC offset")
    try:
        return spoken_at.date() + timedelta(days=_REPORT[reply])
    except OverflowError as exc:
        raise ValueError("resolved day is outside the supported calendar") from exc
