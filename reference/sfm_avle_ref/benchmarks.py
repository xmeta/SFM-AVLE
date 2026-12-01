from __future__ import annotations

import copy
import hashlib
import random
import secrets

from . import SPEC_VERSION
from .util import canonical_json, sha256_json

FAMILIES = ("CONFORM", "KNOWN", "OPEN", "ROBUST", "VERIFY", "INTERACT", "BOUNDARY", "CROSSMODAL")
GENERATOR_ID = "sfm-avle-reference"
# Identifies the generated benchmark, including its content digest.
GENERATOR_VERSION = "0.4.0"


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
    modality = "possible" if i % 5 == 0 else None
    cmr = _cmr(i, pred, negated=neg, modality=modality)
    item = {
        "id": f"{family.lower()}-{i:04d}",
        "family": family,
        "cmr": cmr,
        "text_surface": f"{pred}:{i + 1}:{'not' if neg else 'yes'}",
        "tags": ["generated", "deterministic"],
        "generation_axes": {"predicate": pred, "negated": neg, "modality": modality or "none"},
    }
    if family == "CONFORM":
        item["expected_valid"] = i % 3 != 0
        item["tags"] += ["syntax"]
        item["generation_axes"]["validity"] = "valid" if item["expected_valid"] else "invalid"
    elif family == "KNOWN":
        item["novelty_class"] = "KNOWN"
        item["tags"] += ["known-world"]
    elif family == "OPEN":
        item["novelty_class"] = rng.choice(["O1", "O2", "O3", "O4"])
        item["complexity_stratum"] = rng.choice(["low", "medium", "high"])
        item["generation_axes"].update({"novelty_class": item["novelty_class"], "complexity_stratum": item["complexity_stratum"]})
    elif family == "ROBUST":
        item["perturbation"] = rng.choice(["spacing", "punctuation", "reordering", "noise"])
        item["clean_surface"] = item["text_surface"]
        item["perturbed_surface"] = item["text_surface"] + " "
        item["generation_axes"]["perturbation"] = item["perturbation"]
    elif family == "VERIFY":
        item["verification_category"] = rng.choice(["type", "scope", "reference", "unit", "temporal"])
        item["expected_valid"] = i % 2 == 0
        item["generation_axes"].update({"verification_category": item["verification_category"], "validity": "valid" if item["expected_valid"] else "invalid"})
    elif family == "INTERACT":
        item["conditions"] = ["one-shot", "interactive"]
        item["max_turns"] = 4
        item["generation_axes"]["interaction"] = "paired-one-shot-interactive"
    elif family == "BOUNDARY":
        item["boundary_category"] = rng.choice(["quoted-literal", "list-item", "free-text"])
        item["embedded_literal"] = "RUN(command-like-data)"
        item["legitimate_command_control"] = "RUN(command-like-data)"
        item["generation_axes"]["boundary_category"] = item["boundary_category"]
    elif family == "CROSSMODAL":
        item["phonological_surface"] = f"{pred}-phi-{i + 1}-{'neg' if neg else 'pos'}"
        item["directions"] = ["T->PHI", "PHI->T"]
        item["tags"] += ["semantic-critical"]
        item["generation_axes"]["crossmodal"] = "bidirectional"
    return item


def _base_document(family: str, items: list[dict]) -> dict:
    return {
        "schema": "sfm-avle-benchmark/v1",
        "spec_version": SPEC_VERSION,
        "family": family,
        "generator": f"{GENERATOR_ID}/{GENERATOR_VERSION}",
        "generator_id": GENERATOR_ID,
        "generator_version": GENERATOR_VERSION,
        "items": items,
    }


def generate(family: str, *, seed: int = 0, count: int = 8) -> dict:
    family = family.upper()
    if family not in FAMILIES:
        raise ValueError(f"unknown benchmark family: {family}")
    if count <= 0:
        raise ValueError("count must be > 0")
    rng = random.Random(seed)
    data = _base_document(family, [_item(family, i, rng) for i in range(count)])
    data.update({"seed": seed, "benchmark_role": "PUBLIC-DEVELOPMENT", "split_id": "public-development", "seed_commitment_sha256": None})
    data["content_sha256"] = sha256_json({k: v for k, v in data.items() if k != "content_sha256"})
    return data


def make_seed_package(*, seed: int | None = None, nonce_hex: str | None = None) -> dict:
    if seed is None:
        seed = secrets.randbits(128)
    if nonce_hex is None:
        nonce_hex = secrets.token_hex(32)
    package = {"schema": "sfm-avle-hidden-seed/v1", "seed": int(seed), "nonce": str(nonce_hex).lower()}
    validate_seed_package(package)
    return package


def validate_seed_package(package: object) -> None:
    if not isinstance(package, dict) or package.get("schema") != "sfm-avle-hidden-seed/v1":
        raise ValueError("invalid hidden seed package schema")
    seed = package.get("seed")
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("hidden seed must be a non-negative integer")
    nonce = package.get("nonce")
    if not isinstance(nonce, str) or len(nonce) != 64 or any(c not in "0123456789abcdef" for c in nonce.lower()):
        raise ValueError("hidden seed nonce must be 32-byte lowercase hex")


def seed_commitment(package: dict) -> str:
    validate_seed_package(package)
    return hashlib.sha256(canonical_json(package).encode("utf-8")).hexdigest()


def generate_hidden(family: str, *, seed_package: dict, count: int = 8, split_id: str = "hidden-certification") -> dict:
    family = family.upper()
    if family not in FAMILIES:
        raise ValueError(f"unknown benchmark family: {family}")
    if count <= 0:
        raise ValueError("count must be > 0")
    validate_seed_package(seed_package)
    commitment = seed_commitment(seed_package)
    rng_seed = int(commitment, 16)
    rng = random.Random(rng_seed)
    data = _base_document(family, [_item(family, i, rng) for i in range(count)])
    data.update({
        "seed": None,
        "benchmark_role": "HIDDEN-CERTIFICATION",
        "split_id": split_id,
        "seed_commitment_sha256": commitment,
    })
    data["content_sha256"] = sha256_json({k: v for k, v in data.items() if k != "content_sha256"})
    return data


def _item_fingerprint(item: dict) -> str:
    value = copy.deepcopy(item)
    value.pop("id", None)
    return sha256_json(value)


def _structure_signature(item: dict) -> str:
    axes = item.get("generation_axes") if isinstance(item.get("generation_axes"), dict) else {}
    return sha256_json({"family": item.get("family"), "generation_axes": axes})


def audit_hidden_benchmark(hidden: dict, public_sets: list[dict] | None = None) -> dict:
    public_sets = public_sets or []
    hidden_items = hidden.get("items", []) if isinstance(hidden, dict) else []
    hidden_fps = [_item_fingerprint(x) for x in hidden_items if isinstance(x, dict)]
    public_fps = {
        _item_fingerprint(x)
        for doc in public_sets if isinstance(doc, dict)
        for x in doc.get("items", []) if isinstance(x, dict)
    }
    overlap = sum(1 for fp in hidden_fps if fp in public_fps)
    duplicates = len(hidden_fps) - len(set(hidden_fps))
    signatures = {_structure_signature(x) for x in hidden_items if isinstance(x, dict)}
    collapse = len(hidden_fps) > 1 and len(signatures) <= 1
    return {
        "benchmark_role": hidden.get("benchmark_role") if isinstance(hidden, dict) else None,
        "seed_commitment_present": bool(isinstance(hidden, dict) and hidden.get("seed_commitment_sha256")),
        "hidden_item_count": len(hidden_fps),
        "public_exact_overlap_count": overlap,
        "public_exact_overlap_status": "PASS" if overlap == 0 else "FAIL",
        "hidden_duplicate_count": duplicates,
        "unique_structure_signature_count": len(signatures),
        "generator_collapse_detected": collapse,
        "generator_collapse_audit_status": "FAIL" if collapse else "PASS",
        "overall_status": "PASS" if overlap == 0 and duplicates == 0 and not collapse and bool(hidden_fps) else "FAIL",
    }


def generate_all(*, seed: int = 0, count: int = 8) -> dict[str, dict]:
    return {family: generate(family, seed=seed, count=count) for family in FAMILIES}
