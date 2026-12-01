"""Evaluate frozen, finite formal-text trials for SFM-AVLE §22E."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from .decoder_trial import identifier, parse_json
from .util import canonical_json

PROTOCOL = "SFM-AVLE-LEXGEN/1.0.0"
RECEIVER_INPUTS = ["message", "context"]
UNSENT = {"NO_OUTPUT", "NOT_RUN", "UNSUPPORTED"}
SENT = {"DECODED", "INVALID_FORM", "DECODE_FAILURE", "AMBIGUOUS"}
NOVEL_STRATA = {"novel-combination", "novel-structure", "grounded-new-primitive", "definition-reuse"}
BASELINE_STRATA = {"known", "conventional"}
MECHANISMS = {"compositional", "code-control"}


def object_value(value, field):
    if not isinstance(value, dict):
        raise ValueError(f"{field}: expected an object")
    return value


def fixed_keys(value, keys, field):
    if set(object_value(value, field)) != set(keys):
        raise ValueError(f"{field}: unexpected or missing fields")


def require(condition, error):
    if not condition:
        raise ValueError(error)


def positive_integer(value, field):
    require(type(value) is int and value > 0, f"{field}: positive integer required")
    return value


def hashed_object(raw, expected, field):
    require(sha256(raw).hexdigest() == expected, f"{field}: SHA-256 mismatch")
    return object_value(parse_json(raw), field)


def load_design(contract_bytes, benchmark_bytes, gold_bytes, shared_bytes, expected_contract_sha256):
    contract = hashed_object(contract_bytes, expected_contract_sha256, "contract")
    design_id = identifier(contract.get("design_id"), "design_id")
    require(contract.get("protocol_id") == PROTOCOL
            and contract.get("channel") == "FORMAL-TEXT"
            and contract.get("evidence") == "public-development-formal-text"
            and contract.get("fidelity_rule") == "EXACT-EXTENSION-AND-REGISTERED-ARGUMENTS"
            and contract.get("acquisition_state") == "NOT_RUN", "unsupported reference contract")
    require(contract.get("encoder_inputs") == ["stimulus"]
            and contract.get("decoder_inputs") == RECEIVER_INPUTS, "unexpected endpoint inputs")

    benchmark = hashed_object(benchmark_bytes, contract.get("benchmark_sha256"), "benchmark")
    gold = hashed_object(gold_bytes, contract.get("gold_sha256"), "gold")
    shared = hashed_object(shared_bytes, contract.get("shared_sha256"), "shared")
    identifier(benchmark.get("version"), "benchmark version")
    identifier(gold.get("version"), "gold version")
    budget = positive_integer(contract.get("budget_utf8_bytes"), "budget_utf8_bytes")
    condition_count = positive_integer(gold.get("condition_count"), "condition_count")

    strata = benchmark.get("strata")
    require(isinstance(strata, list) and all(isinstance(s, str) and s and s != "all" for s in strata)
            and len(strata) == len(set(strata)), "invalid benchmark strata")
    contexts = object_value(benchmark.get("contexts"), "contexts")
    require(all(isinstance(v, str) and v.strip() for v in contexts.values())
            and len(contexts) == len(set(contexts.values())), "contexts require distinct, visible descriptions")
    items = object_value(benchmark.get("items"), "benchmark items")
    expected = object_value(gold.get("items"), "gold items")
    require(expected.keys() <= items.keys(), "gold contains unknown item IDs")
    for item_id, item in items.items():
        identifier(item_id, "item id")
        fixed_keys(item, {"stratum", "context", "meaning_class", "stimulus"}, f"item {item_id}")
        require(item["stratum"] in strata and isinstance(item["context"], str)
                and item["context"] in contexts, f"unregistered stratum or context: {item_id}")
        identifier(item["meaning_class"], "meaning class")
        object_value(item["stimulus"], "stimulus")
        if item_id in expected:
            check_meaning(expected[item_id], condition_count, "gold meaning", gold=True)

    # The declared equivalence relation is independent of the submitted surfaces.
    # Extensional equality can coexist with distinct structural diagnostics.
    class_meanings = {}
    meaning_classes = {}
    for item_id, meaning in expected.items():
        meaning_class = items[item_id]["meaning_class"]
        key = (meaning["signature"], canonical_json(meaning["arguments"]))
        if (class_meanings.setdefault(meaning_class, key) != key
                or meaning_classes.setdefault(key, meaning_class) != meaning_class):
            raise ValueError("gold extension/arguments disagree with registered meaning classes")

    baseline = {key for key, item in items.items() if item["stratum"] in BASELINE_STRATA}
    known_classes = {items[key]["meaning_class"] for key in baseline}
    novel_items = {key for key, item in items.items() if item["stratum"] in NOVEL_STRATA}
    known_overlaps = {key for key in novel_items if items[key]["meaning_class"] in known_classes}

    matched = object_value(benchmark.get("matched_known"), "matched-known mapping")
    require(all(n in items and items[n]["stratum"] in NOVEL_STRATA
                      and isinstance(k, str) and k in items and items[k]["stratum"] == "known"
                      for n, k in matched.items()), "invalid matched-known mapping")
    candidates = object_value(contract.get("candidates"), "candidates")
    require(bool(candidates), "at least one candidate required")
    for candidate_id, candidate in candidates.items():
        identifier(candidate_id, "candidate_id")
        fixed_keys(candidate, {"mode", "mechanism"}, f"candidate {candidate_id}")
        identifier(candidate["mode"], "mode")
        require(candidate["mechanism"] in sorted(MECHANISMS), "unknown mechanism")
    require(contract.get("comparison") == {
        "axes": {"coverage": "maximize", "productive_yield": "maximize",
                 "mean_utf8_bytes": "minimize", "max_utf8_bytes": "minimize"},
        "eligibility": "FULL-COVERAGE-WITHIN-MECHANISM",
    }, "unsupported comparison policy")
    return {"id": design_id, "sha256": expected_contract_sha256, "contract": contract, "budget": budget,
            "benchmark": benchmark, "gold": gold, "shared": shared, "known_classes": known_classes,
            "known_overlaps": known_overlaps, "novel_targets": novel_items - known_overlaps,
            "baseline_gold_complete": baseline <= expected.keys()}


def check_meaning(meaning, n, field, *, gold=False):
    fixed_keys(meaning, {"signature", "structure", "arguments"}, field)
    signature = meaning["signature"]
    require(isinstance(signature, str) and len(signature) == n and set(signature) <= {"0", "1"},
            f"{field}: expected {n} binary world answers")
    if gold:
        require(meaning["structure"] is not None, "gold structure required")
    object_value(meaning["arguments"], f"{field} arguments")


def audit_candidate(design, candidate_id, observation):
    items = design["benchmark"]["items"]
    gold = design["gold"]["items"]
    fixed_keys(observation, {"receiver_inputs", "shared_sha256", "attempts"}, "observation")
    require(observation["receiver_inputs"] == RECEIVER_INPUTS,
            f"undeclared receiver access: {candidate_id}")
    require(observation["shared_sha256"] == design["contract"]["shared_sha256"],
            f"undeclared shared material: {candidate_id}")
    attempts = observation["attempts"]
    fixed_keys(attempts, items, f"attempts for {candidate_id}")

    rows = {}
    surface_groups = defaultdict(list)
    for item_id, attempt in attempts.items():
        fixed_keys(attempt, {"state", "message", "decoded", "segmentation"}, f"attempt {item_id}")
        state, message, decoded, segmentation = (attempt[k] for k in
                                                ("state", "message", "decoded", "segmentation"))
        require(state in sorted(SENT | UNSENT), f"unknown attempt state: {item_id}")
        require(segmentation in ("PASS", "FAIL", "NOT_RUN", "NOT_APPLICABLE"),
                f"unknown segmentation state: {item_id}")
        if state in SENT:
            require(isinstance(message, str) and bool(message), f"message required: {item_id}")
        else:
            require(message is None and segmentation in ("NOT_RUN", "NOT_APPLICABLE"),
                    f"unsent attempt carries observations: {item_id}")
        if state == "DECODED":
            check_meaning(decoded, design["gold"]["condition_count"], f"decoded meaning for {item_id}")
        else:
            require(decoded is None, f"unexpected decoding: {item_id}")

        cost = len(message.encode("utf-8")) if message is not None else None
        over_budget = cost is not None and cost > design["budget"]
        generated = state in SENT - {"INVALID_FORM"} and not over_budget
        item = items[item_id]
        if generated:
            context = design["benchmark"]["contexts"][item["context"]]
            surface_groups[(context, message)].append(item_id)
        rows[item_id] = {
            **attempt, "stratum": item["stratum"], "meaning_class": item["meaning_class"],
            "context": item["context"], "utf8_bytes": cost, "generated_in_budget": generated,
            "over_budget": over_budget, "novel_meaning_target": item_id in design["novel_targets"],
        }

    collisions = []
    for group in surface_groups.values():
        classes = sorted({items[i]["meaning_class"] for i in group})
        if len(classes) > 1:
            collisions.append({"item_ids": sorted(group), "meaning_classes": classes})
    collision_items = {i for g in collisions for i in g["item_ids"]}

    for item_id, row in rows.items():
        target = gold.get(item_id)
        decoded = row["decoded"]
        usable = row["generated_in_budget"] and item_id not in collision_items and decoded is not None
        row["context_collision"] = item_id in collision_items
        row["extension_match"] = None if decoded is None or target is None else (
            decoded["signature"] == target["signature"])
        row["structure_match"] = None if decoded is None or target is None else (
            canonical_json(decoded["structure"]) == canonical_json(target["structure"]))
        slots = target["arguments"] if target is not None else {}
        row["argument_slots"] = len(slots)
        row["correct_argument_slots"] = sum(
            usable and key in decoded["arguments"]
            and canonical_json(decoded["arguments"][key]) == canonical_json(value)
            for key, value in slots.items()
        )
        row["argument_exact"] = None if not slots else (
            usable and row["argument_slots"] == row["correct_argument_slots"]
            and decoded["arguments"].keys() == slots.keys())
        if target is None:
            row["outcome"] = "GOLD_MISSING"
        elif row["over_budget"]:
            row["outcome"] = "OVER_BUDGET"
        elif row["context_collision"]:
            row["outcome"] = "CONTEXT_COLLISION"
        elif not usable:
            row["outcome"] = row["state"]
        elif not row["extension_match"]:
            row["outcome"] = "MEANING_MISMATCH"
        elif row["argument_exact"] is False:
            row["outcome"] = "ARGUMENT_MISMATCH"
        else:
            row["outcome"] = "SUCCESS"
    return rows, sorted(collisions, key=lambda group: group["item_ids"])


def measurement(kind, unit, state, numerator=None, denominator=None):
    if state == "OK" and kind in ("rate", "mean") and denominator == 0:
        state = "ZERO_DENOMINATOR"
    if state != "OK":
        numerator = None
    value = numerator
    if state == "OK" and kind in ("rate", "mean"):
        value = numerator / denominator
    return {"kind": kind, "unit": unit, "state": state, "numerator": numerator,
            "denominator": None if state == "NOT_APPLICABLE" else denominator, "value": value}


def rate(numerator, denominator, state="OK"):
    return measurement("rate", "1", state, numerator, denominator)


def cell_states(rows):
    if not rows:
        return "EMPTY_DOMAIN", "EMPTY_DOMAIN"
    missing = sum(row["state"] == "NOT_RUN" for row in rows)
    run = "NOT_RUN" if missing == len(rows) else "INCOMPLETE" if missing else "OK"
    return run, "GOLD_MISSING" if any(r["outcome"] == "GOLD_MISSING" for r in rows) else run


def productive_yield(rows, applicable, baseline_gold_complete):
    unit = "meaning-class"
    if not applicable:
        return measurement("count", unit, "NOT_APPLICABLE")
    novelty_rows = [row for row in rows if row["stratum"] in NOVEL_STRATA]
    if novelty_rows and (
        not baseline_gold_complete or any(row["outcome"] == "GOLD_MISSING" for row in novelty_rows)
    ):
        return measurement("count", unit, "GOLD_MISSING")
    targets = [row for row in novelty_rows if row["novel_meaning_target"]]
    _, state = cell_states(targets)
    distinct = {row["meaning_class"] for row in targets}
    recovered = {row["meaning_class"] for row in targets if row["outcome"] == "SUCCESS"}
    return measurement("count", unit, state, len(recovered), len(distinct))


def communication_cost(rows, run_state, gold_state, success):
    unit = "utf8-byte"
    attempted = [row["utf8_bytes"] for row in rows if row["utf8_bytes"] is not None]
    observed_state = run_state if run_state in ("EMPTY_DOMAIN", "NOT_RUN") else "OK"
    observed_count = None if observed_state == "NOT_RUN" else len(attempted)
    max_state = "ZERO_DENOMINATOR" if observed_state == "OK" and not attempted else observed_state
    comparable_state = gold_state
    if gold_state == "OK" and success != len(rows):
        comparable_state = "PARTIAL_FIDELITY"
    total, maximum = sum(attempted), max(attempted, default=None)
    return {
        "attempted_total": measurement("total", unit, observed_state, total, observed_count),
        "attempted_max": measurement("maximum", unit, max_state, maximum, observed_count),
        "mean": measurement("mean", unit, comparable_state, total, len(rows)),
        "max": measurement("maximum", unit, comparable_state, maximum, len(rows)),
    }


def summarize(rows, mechanism, novel_applicable, baseline_gold_complete):
    run_state, gold_state = cell_states(rows)
    counts = Counter(row["outcome"] for row in rows)
    generated = sum(row["generated_in_budget"] for row in rows)
    success = counts["SUCCESS"]
    generated_denominator = generated if run_state in ("OK", "EMPTY_DOMAIN") else None
    compositional = mechanism == "compositional"
    composition_state = gold_state if compositional else "NOT_APPLICABLE"
    slot_count = sum(row["argument_slots"] for row in rows)
    argument_state = "NOT_APPLICABLE" if gold_state == "OK" and not slot_count else gold_state
    return {
        "targets": len(rows), "outcome_counts": dict(sorted(counts.items())),
        "segmentation_counts": dict(sorted(Counter(row["segmentation"] for row in rows).items())),
        "generation": rate(generated, len(rows), run_state),
        "coverage": rate(success, len(rows), gold_state),
        "recoverability_given_generation": rate(success, generated_denominator, gold_state),
        "composition_structure": rate(sum(row["generated_in_budget"] and not row["context_collision"]
                                           and row["structure_match"] is True for row in rows),
                                      len(rows), composition_state),
        "composition_extension": rate(sum(row["generated_in_budget"] and not row["context_collision"]
                                          and row["extension_match"] is True for row in rows),
                                      len(rows), composition_state),
        "argument_slots": rate(sum(r["correct_argument_slots"] for r in rows),
                               None if gold_state == "GOLD_MISSING" else slot_count, argument_state),
        "argument_exact": rate(sum(r["argument_exact"] is True for r in rows),
                               None if gold_state == "GOLD_MISSING" else
                               sum(r["argument_exact"] is not None for r in rows), argument_state),
        "productive_yield": productive_yield(rows, compositional and novel_applicable, baseline_gold_complete),
        "context_collision_items": rate(sum(r["context_collision"] for r in rows), generated_denominator, gold_state),
        "utf8_bytes": communication_cost(rows, run_state, gold_state, success),
    }


def pareto(cells, mechanism):
    axes = ["coverage", "mean_utf8_bytes", "max_utf8_bytes"]
    use_yield = mechanism == "compositional" and any(
        cell["productive_yield"]["state"] not in ("NOT_APPLICABLE", "EMPTY_DOMAIN") for cell in cells.values())
    if use_yield:
        axes.insert(1, "productive_yield")
    vectors, excluded = {}, {}
    for candidate_id, cell in cells.items():
        cost = cell["utf8_bytes"]
        yield_measure = cell["productive_yield"]
        if cost["mean"]["state"] != "OK":
            excluded[candidate_id] = cost["mean"]["state"]
        elif use_yield and yield_measure["state"] != "OK":
            excluded[candidate_id] = yield_measure["state"]
        else:
            # Identical full denominators allow comparison of exact byte sums instead of float means.
            yield_axis = (yield_measure["value"],) if use_yield else ()
            vectors[candidate_id] = (cell["coverage"]["numerator"], *yield_axis,
                                     -cost["mean"]["numerator"], -cost["max"]["value"])
    front = []
    for candidate_id, vector in vectors.items():
        if not any(other != vector and all(a >= b for a, b in zip(other, vector, strict=True))
                   for other in vectors.values()):
            front.append(candidate_id)
    return {"axes": axes, "eligible": sorted(vectors), "front": sorted(front),
            "excluded": excluded}


def evaluate(design, observations):
    fixed_keys(observations, {"contract_sha256", "candidates"}, "observations")
    require(observations["contract_sha256"] == design["sha256"], "observation contract mismatch")
    contract, benchmark, gold = (design[k] for k in ("contract", "benchmark", "gold"))
    candidates = contract["candidates"]
    fixed_keys(observations["candidates"], candidates, "candidate observations")
    result = {
        "protocol_id": PROTOCOL, "design_id": design["id"], "contract_sha256": design["sha256"],
        "benchmark_version": benchmark["version"], "benchmark_sha256": contract["benchmark_sha256"],
        "gold_version": gold["version"], "gold_sha256": contract["gold_sha256"],
        "shared_sha256": contract["shared_sha256"], "condition_count": gold["condition_count"],
        "budget_utf8_bytes": design["budget"], "evidence": contract["evidence"], "channel": contract["channel"],
        "acquisition_and_reuse": {
            "learning_time": measurement("total", "second", contract["acquisition_state"]),
            "learning_trials": measurement("total", "trial", contract["acquisition_state"]),
            "definition_cost": measurement("total", "utf8-byte", contract["acquisition_state"]),
            "repair_cost": measurement("total", "utf8-byte", contract["acquisition_state"]),
            "reuse_cost": measurement("total", "utf8-byte", contract["acquisition_state"]),
        },
        "concept_novelty": {
            "known_classes": sorted(design["known_classes"]),
            "known_overlap_items": sorted(design["known_overlaps"]),
            "target_novel_classes": sorted({benchmark["items"][key]["meaning_class"]
                                           for key in design["novel_targets"]}),
        },
        "matched_known": benchmark["matched_known"], "candidates": {},
    }
    groups = {"all": list(benchmark["items"])}
    groups.update({stratum: [key for key, item in benchmark["items"].items() if item["stratum"] == stratum]
                   for stratum in benchmark["strata"]})
    for candidate_id, registration in candidates.items():
        rows, collisions = audit_candidate(design, candidate_id, observations["candidates"][candidate_id])
        mechanism = registration["mechanism"]
        result["candidates"][candidate_id] = {
            **registration, "rows": rows, "collision_groups": collisions,
            "cells": {group: summarize(
                [rows[key] for key in keys], mechanism,
                group in NOVEL_STRATA or group == "all" and bool(NOVEL_STRATA.intersection(benchmark["strata"])),
                design["baseline_gold_complete"])
                for group, keys in groups.items()},
        }
    result["pareto"] = {group: {
        mechanism: pareto({key: c["cells"][group] for key, c in result["candidates"].items()
                           if c["mechanism"] == mechanism}, mechanism)
        for mechanism in sorted(MECHANISMS)
    } for group in groups}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("contract", "benchmark", "gold", "shared", "observations"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--expect-contract-sha256", required=True)
    args = parser.parse_args()
    try:
        design = load_design(args.contract.read_bytes(), args.benchmark.read_bytes(), args.gold.read_bytes(),
                             args.shared.read_bytes(), args.expect_contract_sha256)
        raw = args.observations.read_bytes()
        result = evaluate(design, parse_json(raw))
        result["observations_sha256"] = sha256(raw).hexdigest()
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
