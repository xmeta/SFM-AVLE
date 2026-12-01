"""Replay the public LEXGEN comparison and emit auditable, deterministic JSON."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from research.tavi import compact, language
from sfm_avle_ref.identifiability import PROTOCOL as IDENT_PROTOCOL, audit
from sfm_avle_ref.lexgen import RECEIVER_INPUTS, evaluate, load_design

HERE = Path(__file__).resolve().parent
CONTRACT_SHA256 = "c1909d61a5e07baf159c1982f3c986831c5b8b4fba5a05840181100db6f3f397"
CONTEXT = "Both endpoints see the same single displayed object."
ARTIFACTS = ("contract", "benchmark", "gold", "shared")
PARSER_RECORD = "lojban-syntax.json"


def load():
    return load_design(*((HERE / f"{name}.json").read_bytes() for name in ARTIFACTS), CONTRACT_SHA256)


def signed_vector(stimulus):
    signed = dict(stimulus["signed"])
    return tuple(signed.get(feature, 0) for feature in language.FEATURES)


def tavi_word(stimulus, _shared):
    return language.encode(signed_vector(stimulus))


def tavi_code(stimulus, _shared):
    return compact.encode(signed_vector(stimulus))


def lojban_phrase(stimulus, shared):
    lexicon = shared["lojban-phrase"]
    clauses = [("ti " if sign == 1 else "ti na ") + lexicon[feature]
               for feature, sign in stimulus["signed"]]
    return "ge " + " gi ".join(clauses)


def gloss_phrase(stimulus, _shared):
    return " AND ".join(feature if sign == 1 else f"NOT {feature}"
                        for feature, sign in stimulus["signed"])


def decoded_meaning(literals, shared, truth_evaluator=None):
    features = shared["feature_order"]
    if not literals or len(literals) != len(dict(literals)):
        raise ValueError("empty expression or repeated feature")
    canonical = sorted(literals, key=lambda literal: features.index(literal[0]))
    if truth_evaluator is None:
        tests = [(features.index(feature), sign == 1) for feature, sign in canonical]

        def truth_evaluator(world):
            return all(world[index] == required for index, required in tests)

    signature = "".join("1" if truth_evaluator(world) else "0"
                        for world in product((False, True), repeat=len(features)))
    return {"signature": signature, "structure": [list(literal) for literal in canonical],
            "arguments": {"arity": 1, "type": "object", "role": "bearer", "binding": shared["subject"]}}


def recover_tavi_word(message, shared):
    states = language.decode(message)
    return decoded_meaning([(f, s) for f, s in zip(language.FEATURES, states, strict=True) if s], shared,
                           lambda world: language.matches(states, world))


def recover_tavi_code(message, shared):
    states = compact.decode(message)
    return decoded_meaning([(f, s) for f, s in zip(language.FEATURES, states, strict=True) if s], shared,
                           lambda world: language.matches(states, world))


def recover_lojban_phrase(message, shared):
    # Only the documented two-clause, shared-ti research mapping is implemented here.
    parts = message.removeprefix("ge ").split(" gi ")
    if not message.startswith("ge ") or len(parts) != 2:
        raise ValueError("expected two forethought-joined clauses")
    word_to_feature = {word: feature for feature, word in shared["lojban-phrase"].items()}
    literals = []
    for clause in parts:
        if not clause.startswith("ti "):
            raise ValueError("expected an explicit displayed object")
        predicate = clause[3:]
        negative = predicate.startswith("na ")
        feature = word_to_feature.get(predicate.removeprefix("na "))
        if feature is None:
            raise ValueError("unknown predicate")
        literals.append((feature, -1 if negative else 1))
    return decoded_meaning(literals, shared)


def recover_gloss_phrase(message, shared):
    literals = []
    for token in message.split(" AND "):
        feature = token.removeprefix("NOT ")
        if feature not in shared["feature_order"]:
            raise ValueError("unknown grounded feature")
        literals.append((feature, -1 if token.startswith("NOT ") else 1))
    return decoded_meaning(literals, shared)


ADAPTERS = {
    "tavi-word": (tavi_word, recover_tavi_word),
    "tavi-code": (tavi_code, recover_tavi_code),
    "lojban-phrase": (lojban_phrase, recover_lojban_phrase),
    "gloss-phrase": (gloss_phrase, recover_gloss_phrase),
}


def receive(decoder, message, context, shared):
    if context != CONTEXT:
        raise ValueError("out-of-contract grounding")
    return decoder(message, shared)


def observe(design):
    shared = design["shared"]
    benchmark = design["benchmark"]
    candidates = {}
    for candidate_id, (encoder, decoder) in ADAPTERS.items():
        attempts = {}
        for key, item in benchmark["items"].items():
            message = encoder(item["stimulus"], shared)
            context = benchmark["contexts"][item["context"]]
            decoded = receive(decoder, message, context, shared)
            attempts[key] = {"state": "DECODED", "message": message, "decoded": decoded,
                             "segmentation": ("PASS" if candidate_id == "tavi-word" else
                                              "NOT_APPLICABLE" if candidate_id == "tavi-code" else "NOT_RUN")}
        candidates[candidate_id] = {"receiver_inputs": RECEIVER_INPUTS,
                                    "shared_sha256": design["contract"]["shared_sha256"], "attempts": attempts}
    return {"contract_sha256": design["sha256"], "candidates": candidates}


def encoded_json(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def audit_oracle(design):
    gold = design["gold"]
    ident = audit(encoded_json({
        "protocol_id": IDENT_PROTOCOL, "design_id": design["id"],
        "condition_ids": [f"world-{i:03}" for i in range(gold["condition_count"])],
        "forms": [{"id": key, "answers": list(meaning["signature"])}
                  for key, meaning in sorted(gold["items"].items())],
    }))
    if ident["status"] != "DISTINGUISHABLE":
        raise ValueError("pilot oracle does not distinguish the registered meanings")
    return ident


def parser_evidence(observations):
    record = json.loads((HERE / PARSER_RECORD).read_bytes())
    attempts = observations["candidates"]["lojban-phrase"]["attempts"]
    expected = {key: row["message"] for key, row in attempts.items()}
    if set(record["rows"]) != set(expected) or any(
        row != {"message": expected[key], "utf8_bytes": len(expected[key].encode("utf-8")),
                "parse_end": len(expected[key].encode("utf-8")), "parse_error": 0,
                "ast_end": len(expected[key].encode("utf-8")), "ast_error": 0, "ast_truncated": 0}
        for key, row in record["rows"].items()
    ):
        raise ValueError("recorded Lojban syntax evidence is incomplete or stale")
    return record


def replay(design, observations):
    result = evaluate(design, observations)
    result["observations_sha256"] = sha256(encoded_json(observations)).hexdigest()
    result["gold_identifiability"] = audit_oracle(design)
    result["lojban_syntax_evidence"] = parser_evidence(observations)
    source_files = ("research/lexgen/run.py", "research/lexgen/verify_lojban.mjs", "research/tavi/language.py",
                    "research/tavi/compact.py", "reference/sfm_avle_ref/lexgen.py",
                    "reference/sfm_avle_ref/identifiability.py")
    root = HERE.parents[1]
    result["source_sha256"] = {name: sha256((root / name).read_bytes()).hexdigest() for name in source_files}
    result["shared_manifest_utf8_bytes"] = (HERE / "shared.json").stat().st_size
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--observations", action="store_true")
    args = parser.parse_args()
    design = load()
    observations = observe(design)
    if args.observations:
        print(encoded_json(observations).decode("utf-8"), end="")
        return
    raw = encoded_json(replay(design, observations))
    if args.check:
        if raw != (HERE / "results.json").read_bytes():
            parser.exit(1, "frozen LEXGEN results differ\n")
    else:
        print(raw.decode("utf-8"), end="")


if __name__ == "__main__":
    main()
