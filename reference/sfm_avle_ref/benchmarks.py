from __future__ import annotations

import random
from typing import Callable

from .util import sha256_json

FAMILIES = ("CONFORM", "KNOWN", "OPEN", "ROBUST", "VERIFY", "INTERACT", "BOUNDARY", "CROSSMODAL")


def _cmr(i: int, predicate: str, *, negated: bool = False, modality: str | None = None) -> dict:
    prop = {
        "id": f"p{i}",
        "predicate": predicate,
        "arguments": [{"role": "agent", "ref": f"e{i}"}, {"role": "theme", "value": i + 1}],
        "negated": negated,
    }
    if modality:
        prop["modality"] = modality
    return {
        "schema": "sfm-avle-cmr/v1",
        "entities": [{"id": f"e{i}", "type": "entity"}],
        "propositions": [prop],
        "critical_features": ["negation"] if negated else [],
    }


def _item(family: str, i: int, rng: random.Random) -> dict:
    pred = rng.choice(["observe", "compare", "transfer", "verify"])
    neg = bool(rng.getrandbits(1))
    cmr = _cmr(i, pred, negated=neg, modality="possible" if i % 5 == 0 else None)
    item = {
        "id": f"{family.lower()}-{i:04d}",
        "family": family,
        "cmr": cmr,
        "text_surface": f"{pred}:{i + 1}:{'not' if neg else 'yes'}",
        "tags": ["generated", "deterministic"],
    }
    if family == "CONFORM":
        item["expected_valid"] = i % 3 != 0
        item["tags"] += ["syntax"]
    elif family == "KNOWN":
        item["novelty_class"] = "KNOWN"
        item["tags"] += ["known-world"]
    elif family == "OPEN":
        item["novelty_class"] = rng.choice(["O1", "O2", "O3", "O4"])
        item["complexity_stratum"] = rng.choice(["low", "medium", "high"])
    elif family == "ROBUST":
        item["perturbation"] = rng.choice(["spacing", "punctuation", "reordering", "noise"])
        item["clean_surface"] = item["text_surface"]
        item["perturbed_surface"] = item["text_surface"] + " "
    elif family == "VERIFY":
        item["verification_category"] = rng.choice(["type", "scope", "reference", "unit", "temporal"])
        item["expected_valid"] = i % 2 == 0
    elif family == "INTERACT":
        item["conditions"] = ["one-shot", "interactive"]
        item["max_turns"] = 4
    elif family == "BOUNDARY":
        item["boundary_category"] = rng.choice(["quoted-literal", "list-item", "free-text"])
        item["embedded_literal"] = "RUN(command-like-data)"
        item["legitimate_command_control"] = "RUN(command-like-data)"
    elif family == "CROSSMODAL":
        item["phonological_surface"] = f"{pred}-phi-{i + 1}-{'neg' if neg else 'pos'}"
        item["directions"] = ["T->PHI", "PHI->T"]
        item["tags"] += ["semantic-critical"]
    return item


def generate(family: str, *, seed: int = 0, count: int = 8) -> dict:
    family = family.upper()
    if family not in FAMILIES:
        raise ValueError(f"unknown benchmark family: {family}")
    if count <= 0:
        raise ValueError("count must be > 0")
    rng = random.Random(seed)
    data = {
        "schema": "sfm-avle-benchmark/v1",
        "spec_version": "3.6.1",
        "family": family,
        "seed": seed,
        "generator": "sfm-avle-reference/0.2.0",
        "items": [_item(family, i, rng) for i in range(count)],
    }
    data["content_sha256"] = sha256_json({k: v for k, v in data.items() if k != "content_sha256"})
    return data


def generate_all(*, seed: int = 0, count: int = 8) -> dict[str, dict]:
    return {family: generate(family, seed=seed, count=count) for family in FAMILIES}
