from __future__ import annotations

from .benchmarks import FAMILIES


def validate_cmr(cmr: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(cmr, dict):
        return ["CMR must be an object"]
    if cmr.get("schema") != "sfm-avle-cmr/v1":
        errors.append("unsupported/missing CMR schema")
    props = cmr.get("propositions")
    if not isinstance(props, list) or not props:
        errors.append("CMR propositions must be a non-empty array")
    return errors


def validate_benchmark(doc: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(doc, dict):
        return ["benchmark must be an object"]
    if doc.get("schema") != "sfm-avle-benchmark/v1":
        errors.append("unsupported benchmark schema")
    if doc.get("family") not in FAMILIES:
        errors.append("invalid benchmark family")
    items = doc.get("items")
    if not isinstance(items, list) or not items:
        errors.append("items must be a non-empty array")
    else:
        ids = set()
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(f"item {idx} must be an object")
                continue
            ident = item.get("id")
            if not ident or ident in ids:
                errors.append(f"item {idx} has missing/duplicate id")
            ids.add(ident)
            errors.extend(f"item {idx}: {e}" for e in validate_cmr(item.get("cmr")))
    return errors


def validate_profile(doc: object) -> list[str]:
    if not isinstance(doc, dict):
        return ["profile must be an object"]
    errors = []
    for key in ("profile_id", "calibration_id", "calibration_equivalence_id", "required_metrics"):
        if key not in doc:
            errors.append(f"profile missing {key}")
    if not isinstance(doc.get("required_metrics", []), list):
        errors.append("required_metrics must be an array")
    return errors
