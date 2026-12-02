"""Issue #77: restricted composition bound, actual Tavi runtime and resource audit."""
import argparse
from hashlib import sha1, sha256
from itertools import product
import json
from pathlib import Path

from research.lojban_tavi import compare
from research.tavi import language
from sfm_avle_ref import paired_scope
from research.lexgen import run as lexgen_run

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTRACT_BLOB = "7846312927d74d2f96f59823cb46325ac87888a9"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def blob(data):
    return sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def resource(path, pin):
    data = (ROOT / path).read_bytes()
    require(blob(data) == pin, f"resource changed: {path}")
    return {"bytes": len(data), "sha256": sha256(data).hexdigest(), "git_blob": pin}


def load():
    data = (HERE / "composition_contract.json").read_bytes()
    require(blob(data) == CONTRACT_BLOB, "composition contract changed")
    return json.loads(data), sha256(data).hexdigest()


def bounds(parent, prior):
    # Each class member must contain every mentioned literal once.
    # Every full binary tree has k-1 binary nodes.
    # A chain has k-1 links and all negatives must be right operands.
    totals = {name: 0 for name in ("tavi-literal-payload", "tavi-literal-utterance",
              "lojban-ge-payload", "lojban-ge-utterance", "lojban-short-payload",
              "lojban-short-utterance")}
    maxima = dict.fromkeys(totals, 0)
    count = 0
    for states in product((0, 1, -1), repeat=8):
        if not any(states):
            continue
        count += 1
        k = sum(s != 0 for s in states)
        m = states.count(-1)
        base = sum(f["syllables"] + int("conversion" in f)
                   for s, f in zip(states, parent["features"], strict=True) if s)
        # With a positive first operand: gi'e costs 2; gi'enai costs 3.
        # With no positives, the short policy falls back to the tree.
        lob = base + 2 * (k - 1) + m
        costs = (k, k + 3, lob, lob + 1, lob, lob + 1)
        for name, cost in zip(totals, costs, strict=True):
            totals[name] += cost
            maxima[name] = max(maxima[name], cost)
            message = compare.encode(name, states, parent)
            observed = (sum(len(w) // 2 for w in message.split(" "))
                        if name.startswith("tavi-") else compare.reference_syllable_count(message))
            require(observed == cost, f"per-item bound witness mismatch: {name}, {states}")
    require(count == 6560, "unexpected census size")
    result = {}
    for name, total in totals.items():
        r = prior["candidates"][name]
        require(r["success"] == count and r["matching_world_cells"] == count * 256,
                f"missing parent fidelity witness: {name}")
        measured = r["successful_message_cost"]["syllables"]
        require((measured["total"], measured["max"]) == (total, maxima[name]),
                f"parent cost witness mismatch: {name}")
        result[name] = {"status": "CLASS-OPTIMAL", "total": total, "max": maxima[name],
                        "denominator": count, "scope": "restricted registered class only"}
    return result


def rejected(message, objects):
    try:
        language.interpret(message, objects)
    except ValueError:
        return True
    return False


def actual_tavi(parent):
    worlds = [tuple(bool(mask & (1 << i)) for i in range(8)) for mask in range(256)]
    subject = parent["subject"]["id"]
    count = 0
    for states in compare.MEANINGS:
        message = compare.encode("tavi-literal-utterance", states, parent)
        fields = message.split(" ")
        require(len(fields) == 3 and fields[:2] == ["da", "duku"], "literal target/act mismatch")
        require(language.decode(fields[2]) == states, "literal structure mismatch")
        signature = compare.gold_signature(states)
        for mask, world in enumerate(worlds):
            # Other grounded object has the opposite observations.
            objects = {"duku": world, "dutu": tuple(not v for v in world)}
            act, truth = language.interpret(message, objects)
            require(act == "assert" and truth is bool(signature & (1 << mask)),
                    f"runtime mismatch: {states}, {mask}")
            count += 1
    false_world = (False,) * 8
    true_world = (True,) * 8
    objects = {"duku": true_world, "dutu": false_world}
    require(language.interpret("da duku ka", objects) == ("assert", True), "positive control")
    require(language.interpret("da dutu ka", objects) == ("assert", False), "wrong target")
    require(language.interpret("ke duku ka", objects) == ("ask", True), "wrong act")
    require(rejected("da dutu ka", {"duku": true_world}), "unbound target")
    invalid = ["da duku", "da duku zz", "da duku kaka", "da duku ka ta",
               "da duku  ka", "da duku me ka"]
    for message in invalid:
        require(rejected(message, objects), f"accepted invalid utterance: {message}")
    require(language.interpret("da duku no ka", objects) == ("assert", False), "valid nonclass")
    # Each feature/polarity contrast is legal but changes intended truth.
    flips = 0
    for i, consonant in enumerate(language.CONSONANTS):
        for world in (true_world, false_world):
            pos = language.interpret("da duku " + consonant + "a", {"duku": world})
            neg = language.interpret("da duku " + consonant + "i", {"duku": world})
            require(pos == ("assert", world[i]) and neg == ("assert", not world[i]), "polarity contrast")
            flips += 1
    return {"subject": subject, "meaning_count": len(compare.MEANINGS),
            "world_count": 256, "matching_cells": count,
            "wrong_target": "MEANING_MISMATCH", "wrong_act": "ACT_MISMATCH",
            "unbound_target": "REJECTED", "invalid_rejected": invalid,
            "valid_nonclass": "VALID-OUTSIDE-CLASS", "polarity_contrasts": flips,
            "evidence": "actual language.interpret; not an independent implementation"}


def scope_extension():
    census = paired_scope.build()
    require(len(census["items"]) == 16, "scope denominator mismatch")
    cells = 0
    for item in census["items"]:
        p, d, s, n = paired_scope.axes(item["ast"])
        # independent row/column quantifier test on the same relation mask
        expected = []
        for mask in range(16):
            if s == "xy":
                value = bool(mask & 3) and bool(mask & 12)
            else:
                value = (mask & 5 == 5) or (mask & 10 == 10)
            expected.append(not value if n else value)
        require(item["world_truth"] == expected, "scope oracle disagreement")
        cells += len(expected)
    return {"protocol": census["protocol_id"], "structures": 16, "oracle_cells": cells,
            "candidates": {"tavi": {"state": "UNSUPPORTED", "denominator": 16},
                           "lojban": {"state": "NOT-RUN", "denominator": 16}},
            "comparison": "NOT-ASSESSABLE", "lvl": "NOT-RUN"}


def attributed_resources(contract, parent, inventory, external):
    """Registered file attribution, not the dependency closure of a command."""
    families = contract["resources"]
    common = set(families["common"]) | set(families["evaluator"])
    def size(paths):
        return sum(inventory[p]["bytes"] for p in paths)
    shared_bytes = size(common)
    resources = {}
    for group, members in parent["classes"].items():
        for name in members:
            code = group == "payload-code-16-monosyllables"
            family = ("lojban" if name.startswith("lojban") else "tavi") + ("_code" if code else "_literal")
            specific = set(families[family]) - common
            attributed = common | specific
            specs = {p for p in attributed if p.endswith(".md")}
            resources[name] = {
                "candidate_specific_paths": sorted(specific),
                "shared_local_bytes": shared_bytes,
                "candidate_specific_local_bytes": size(specific),
                "attributed_local_total_bytes": size(attributed),
                "attributed_code_and_data_bytes": size(attributed - specs),
                "attributed_spec_bytes": size(specs),
                "external_parser": external if name.startswith("lojban") else None,
                "learning": "NOT-MEASURED", "introduction": "NOT-MEASURED"}
    return {
        "resource_accounting_schema": "ATTRIBUTED-LOCAL-FILES/1.0.0",
        "resource_accounting_scope": "Registered file attribution; not a minimal decoder or executable dependency closure.",
        "shared_resources": {"paths": sorted(common), "local_bytes": shared_bytes},
        "runtime_dependency_closure": {"state": "NOT-MEASURED", "bytes": None},
        "candidate_resources": resources,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("playground", type=Path)
    args = cli.parse_args()
    contract, digest = load()
    inventory = {p: resource(p, pin) for p, pin in contract["resource_git_blob_pins"].items()}
    parent = compare.load_contract()
    prior = json.loads((HERE / "results.json").read_bytes())
    html = args.playground.read_bytes()
    require(sha256(html).hexdigest() == parent["parser"]["html_sha256"], "parser HTML digest mismatch")
    external = dict(parent["parser"], html_bytes=len(html))
    accounting = attributed_resources(contract, parent, inventory, external)
    lexgen = lexgen_run.load()
    require(len(lexgen["benchmark"]["items"]) == 10, "LEXGEN denominator mismatch")
    replay = lexgen_run.replay(lexgen, lexgen_run.observe(lexgen))
    expected = (ROOT / "research/lexgen/results.json").read_bytes()
    require(lexgen_run.encoded_json(replay) == expected, "LEXGEN replay mismatch")
    out = {"contract_sha256": digest, "resource_inventory": inventory,
           **accounting, "composition_bounds": bounds(parent, prior),
           "tavi_runtime": actual_tavi(parent), "scope_extension": scope_extension(),
           "lexgen": {"denominator": 10, "status": "PARENT-REPLAY-MATCH",
                      "candidates": sorted(lexgen_run.ADAPTERS),
                      "results_sha256": sha256(expected).hexdigest(),
                      "note": "No new blind items; no pooled cost rank."},
           "participants": {"human": "NOT-MEASURED", "ai": "NOT-MEASURED",
                            "audio": "NOT-MEASURED"},
           "certification_effect": "NONE"}
    print(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
