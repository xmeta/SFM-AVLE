"""Session-local, closed object descriptions for Tavi Unified."""
import json
import re

from . import concept_use
from .semantic import analyze


_NAME = re.compile(r"(?:[bcdfghjklmnpqrstvwxyz][aiueo]){1,4}")


class Session:
    """One shared ordered conversation. Only earlier definitions may be used."""

    def __init__(self):
        self._terms = {}

    def expand(self, text):
        """Substitute whole @words only, never inside a quoted payload."""
        if type(text) is not str or len(text) > 8192 or not text.startswith("va "):
            raise ValueError("expected a Unified turn")
        pos = 0
        pieces = []
        length = 0
        while pos < len(text):
            if text[pos] == '"':
                _, end = json.JSONDecoder().raw_decode(text, pos)
            else:
                end = text.find(" ", pos)
                if end == -1:
                    end = len(text)
            word = text[pos:end]
            if word.startswith("@"):
                if word[1:] not in self._terms:
                    raise ValueError("undefined term")
                word = self._terms[word[1:]]
            if not word or (end < len(text) and
                            (text[end] != " " or end + 1 == len(text))):
                raise ValueError("invalid word boundary")
            length += len(word) + bool(pieces)
            if length > 8192:
                raise ValueError("expanded turn too long")
            pieces.append(word)
            pos = end + 1
        expanded = " ".join(pieces)
        analyze(expanded)
        return expanded

    def interpret(self, turn):
        """A definition starts with vivi @name, a use starts with va."""
        if type(turn) is not str or len(turn) > 8192:
            raise ValueError("invalid session turn")
        if turn.startswith("vivi "):
            _, token, text = turn.split(" ", 2)
            if not token.startswith("@"):
                raise ValueError("definition requires @name")
            return self.define(token[1:], text)
        return analyze(self.expand(turn))

    def define(self, name, text):
        """Freeze a closed, executable entity description and return its typed IR."""
        if type(name) is not str or not _NAME.fullmatch(name):
            raise ValueError("expected a name of one to four CV syllables")
        if name in self._terms or len(self._terms) >= 64:
            raise ValueError("duplicate name or full session")
        expanded = self.expand(text)
        # Compiling the predicate on an empty scene validates the supported
        # referential subset without storing any instance or current answer.
        concept_use.select(expanded, ())
        meaning = analyze(expanded)
        self._terms[name] = expanded[3:]
        return meaning

    def select(self, text, scene):
        return concept_use.select(self.expand(text), scene)

    def request(self, text, scene, *, clarification=None):
        extra = self.expand(clarification) if clarification is not None else None
        return concept_use.resolve_request(self.expand(text), scene, clarification=extra)
