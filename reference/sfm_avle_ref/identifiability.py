"""Audit a finite matrix of deterministic gold answers (SFM-AVLE §22C)."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from .decoder_trial import parse_json

PROTOCOL = "SFM-AVLE-IDENT/1.0.0"


def names(values, field, minimum):
    if (not isinstance(values, list) or len(values) < minimum
            or not all(isinstance(v, str) and v.strip() for v in values)
            or len(set(values)) != len(values)):
        raise ValueError(f"invalid or duplicate labels in {field}")


def audit(raw, expected_sha256=None):
    digest = sha256(raw).hexdigest()
    if expected_sha256 is not None and expected_sha256 != digest:
        raise ValueError("design digest mismatch")
    plan = parse_json(raw)
    if not isinstance(plan, dict) or plan.get("protocol_id") != PROTOCOL:
        raise ValueError("invalid protocol_id")
    if not isinstance(plan.get("design_id"), str) or not plan["design_id"].strip():
        raise ValueError("design_id required")
    conditions = plan.get("condition_ids")
    names(conditions, "condition_ids", 1)
    rows = plan.get("forms")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("forms must be an array of objects")
    names([r.get("id") for r in rows], "forms", 2)
    classes = {}
    for row in rows:
        answers = row.get("answers")
        if (not isinstance(answers, list) or len(answers) != len(conditions)
                or not all(isinstance(v, str) and v.strip() for v in answers)):
            raise ValueError("complete nonempty string answers required")
        classes.setdefault(tuple(answers), []).append(row["id"])
    collisions = [group for group in classes.values() if len(group) > 1]
    distance = 0 if collisions else min(
        sum(x != y for x, y in zip(a, b, strict=True)) for a, b in combinations(classes, 2))
    # Best possible lookup when either the condition or the form is hidden.
    by_form = sum(max(Counter(row["answers"]).values()) for row in rows)
    by_condition = sum(max(Counter(col).values())
                       for col in zip(*(r["answers"] for r in rows), strict=True))
    return {"protocol_id": PROTOCOL, "design_id": plan["design_id"], "design_sha256": digest,
            "forms": len(rows), "conditions": len(conditions), "distinct_signatures": len(classes),
            "status": "COLLISIONS" if collisions else "DISTINGUISHABLE",
            "collision_groups": collisions, "minimum_distance": distance,
            "exact_identification_ceiling": len(classes) / len(rows),
            "cells": len(rows) * len(conditions), "form_only_correct": by_form,
            "condition_only_correct": by_condition}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("--expect-sha256")
    args = parser.parse_args()
    try:
        result = audit(args.design.read_bytes(), args.expect_sha256)
    except (ValueError, OSError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
