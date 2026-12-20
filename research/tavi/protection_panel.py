"""Exhaustive single-CV substitution checks for externally selected registers."""
import json
from itertools import product

from . import protected as p


def check(frame, alphabet, receiver):
    count = 0
    for i in range(0, len(frame), 2):
        for cv in alphabet:
            if frame[i:i+2] == cv:
                continue
            try:
                receiver(frame[:i] + cv + frame[i+2:])
            except ValueError:
                count += 1
            else:
                raise AssertionError((frame, i, cv))
    return count


def predicates(wide):
    count = total = rejected = 0
    alphabet = p.WIDE if wide else p.SHORT

    def receive(frame):
        return p.decode(frame, wide=wide)

    for states in product((0, 1, -1), repeat=8):
        if not any(states):
            continue
        frame = p.encode(states, wide=wide)
        if receive(frame) != states:
            raise AssertionError(states)
        count += 1
        total += len(frame)//2
        rejected += check(frame, alphabet, receive)
    return dict(recovered=count, syllables=total, rejected=rejected)


def conversations():
    from . import dialogue
    count = total = rejected = 0
    for text in dialogue.utterances():
        frame = p.protect(text)
        if p.verify(frame) != text or dialogue.decode(p.verify(frame)) != dialogue.decode(text):
            raise AssertionError(text)
        count += 1
        total += len(frame)//2
        rejected += check(frame, p.TALK, p.verify)
    return dict(recovered=count, syllables=total, rejected=rejected)


if __name__ == "__main__":
    print(json.dumps(dict(cv16=predicates(False), cv40=predicates(True),
                          dialogue=conversations()), indent=2))
