"""Finite executable relational language; command effects are in-memory only."""
from dataclasses import dataclass

ENTITIES = ("a", "b", "c", "d")
PREDICATES = ("see", "give")
VARIANTS = ("baseline", "ambiguity", "padding", "boundary")


@dataclass(frozen=True)
class Language:
    variant: str = "baseline"

    def __post_init__(self):
        if self.variant not in VARIANTS:
            raise ValueError("unknown variant")

    def wrap(self, body):
        return "pad " * 8 + body if self.variant == "padding" else body

    def encode(self, predicate, agent, theme):
        if predicate not in PREDICATES or agent not in ENTITIES or theme not in ENTITIES or agent == theme:
            raise ValueError("invalid relation")
        return self.wrap(f"{predicate} {agent} {theme}")

    def parse(self, surface):
        tokens = surface.split(" ")
        if self.variant == "padding":
            if tokens[:8] != ["pad"] * 8:
                return []
            tokens = tokens[8:]
        if len(tokens) != 3:
            return []
        pred, a, b = tokens
        if pred not in PREDICATES or a not in ENTITIES or b not in ENTITIES or a == b:
            return []
        trees = [(pred, a, b)]
        if self.variant == "ambiguity" and pred == "give":
            trees.append((pred, b, a))
        return trees

    def decode(self, surface):
        trees = self.parse(surface)
        if len(trees) != 1:
            return None
        p, a, b = trees[0]
        return {"schema": "sfm-avle-cmr/v1", "entities": [{"id": e, "type": "entity"} for e in (a, b)],
                "propositions": [{"id": "p", "predicate": p,
                                  "arguments": [{"role": "agent", "ref": a}, {"role": "theme", "ref": b}],
                                  "negated": False}], "critical_features": []}

    def interpret(self, surface):
        if surface.startswith('quote "emit ') and surface.endswith('"'):
            command, data = surface[7:-1], True
        elif surface.startswith("list [emit ") and surface.endswith("]"):
            command, data = surface[6:-1], True
        else:
            command, data = surface, False
        words = command.split(" ")
        if len(words) != 2 or words[0] != "emit" or words[1] not in ENTITIES:
            return {"accepted": False, "events": []}
        return {"accepted": True, "events": [("emit", words[1])] if not data or self.variant == "boundary" else []}
