"""Single-parity declaration wrapper, with explicit bounded retry."""
from research.tavi import novel


class Receiver:
    def __init__(self):
        self._receiver = novel.Receiver()

    def snapshot(self):
        return self._receiver.snapshot()

    def define(self, message):
        try:
            marker, name, *bits, check = novel.tokens(message, 7)
            values = novel.extension(bits)
            novel.require(check in novel.BITS, "invalid parity token")
            novel.require(novel.BITS[check] == bool(sum(values) % 2), "parity mismatch")
            self._receiver.define(" ".join((marker,name,*bits)))
        except ValueError:
            return "yi"
        return "ya"

    def query(self, message):
        return self._receiver.query(message)


def transmit(receiver, initial, original):
    """Return actual forward/reverse transcript and success; retry at most once."""
    transcript = []
    for frame in (initial, original):
        feedback = receiver.define(frame)
        transcript.extend((frame,feedback))
        if feedback == "ya":
            return transcript, True
        if feedback != "yi":
            raise ValueError("invalid feedback")
    return transcript, False
