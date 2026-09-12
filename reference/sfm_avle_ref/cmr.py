from __future__ import annotations

from enum import Enum
from typing import Callable

from .util import canonical_json


class EquivalenceStatus(str, Enum):
    EQUIVALENT = "EQUIVALENT"
    NOT_EQUIVALENT = "NOT_EQUIVALENT"
    UNDECIDED = "UNDECIDED"


def _normalized(value: object, parent_key: str | None = None) -> object:
    if isinstance(value, dict):
        return {k: _normalized(v, k) for k, v in sorted(value.items()) if k != "metadata"}
    if isinstance(value, list):
        items = [_normalized(v, parent_key) for v in value]
        if parent_key in {"entities", "propositions", "critical_features"}:
            return sorted(items, key=canonical_json)
        return items
    return value


def canonicalize(cmr: dict) -> dict:
    if not isinstance(cmr, dict):
        raise TypeError("CMR must be a JSON object")
    if "propositions" not in cmr:
        raise ValueError("CMR requires propositions")
    return _normalized(cmr)  # type: ignore[return-value]


def equivalence_is_success(status: EquivalenceStatus | str) -> bool:
    return EquivalenceStatus(status) is EquivalenceStatus.EQUIVALENT


def compare(a: dict, b: dict, proof_checker: Callable[[dict, dict], str] | None = None) -> EquivalenceStatus:
    if canonicalize(a) == canonicalize(b):
        return EquivalenceStatus.EQUIVALENT
    if proof_checker is None:
        return EquivalenceStatus.NOT_EQUIVALENT
    result = proof_checker(a, b)
    try:
        return EquivalenceStatus(result)
    except ValueError as exc:
        raise ValueError(f"invalid proof-checker result: {result}") from exc
