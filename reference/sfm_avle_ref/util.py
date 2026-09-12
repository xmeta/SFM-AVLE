from __future__ import annotations

import hashlib
import json
import math
from typing import Iterable, Sequence


def canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_json(value: object) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def clip01(x: float) -> float:
    return min(1.0, max(0.0, float(x)))


def mean(values: Iterable[float]) -> float:
    vals = [float(v) for v in values]
    if not vals:
        raise ValueError("mean requires at least one value")
    return sum(vals) / len(vals)


def geometric_mean(values: Sequence[float], weights: Sequence[float] | None = None) -> float:
    if not values:
        raise ValueError("geometric_mean requires at least one value")
    vals = [clip01(v) for v in values]
    if weights is None:
        weights = [1.0 / len(vals)] * len(vals)
    if len(weights) != len(vals):
        raise ValueError("weights length mismatch")
    total = sum(float(w) for w in weights)
    if total <= 0:
        raise ValueError("weights must have positive sum")
    norm = [float(w) / total for w in weights]
    if any(v == 0 for v, w in zip(vals, norm) if w > 0):
        return 0.0
    return math.exp(sum(w * math.log(v) for v, w in zip(vals, norm) if w > 0))
