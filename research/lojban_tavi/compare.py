"""Replay the bounded Lojban–Tavi experiment using the pinned public PEG parser."""
import argparse
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess

from research.tavi import compact, language

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTRACT_SHA256 = "5e133ab933f962a110cc1ae5eb95dba9ce51f06725f0d2373d9c15896fa14521"
WORLDS = 256
MEANINGS = tuple(states for states in product((0, 1, -1), repeat=8) if any(states))
OUTCOMES = ("OK", "SYNTAX_REJECTED", "PARTIAL_CONSUMPTION", "AST_TRUNCATED", "RESOURCE_LIMIT",
            "UNSUPPORTED_FRAGMENT", "INVALID_CODE", "AMBIGUOUS", "DUPLICATE", "MEANING_MISMATCH")
SYLLABLE_CONTROLS = (
    ("xunre gi'e cukla", "payload", 6),
    ("xunre gi'enai cukla", "payload", 7),
    ("ti xunre gi'enai cukla", "utterance", 8),
    ("daufei", "code", 2),
)
LOJBAN_DIPHTHONGS = {"ai", "au", "ei", "oi"}
WORLD_MASK = (1 << WORLDS) - 1
BIT_MASKS = tuple(sum(1 << world for world in range(WORLDS) if world & (1 << feature))
                  for feature in range(8))


def signature(states):
    result = WORLD_MASK
    for sign, feature_mask in zip(states, BIT_MASKS, strict=True):
        if sign == 1:
            result &= feature_mask
        elif sign == -1:
            result &= WORLD_MASK ^ feature_mask
    return result


def gold_signature(states):
    # Direct truth conditions, independent of the lowering and bit-mask evaluator.
    required = tuple((feature, sign == 1) for feature, sign in enumerate(states) if sign)
    return sum(1 << world for world in range(WORLDS)
               if all(bool((world >> feature) & 1) == truth for feature, truth in required))


def load_contract():
    data = (HERE / "contract.json").read_bytes()
    if sha256(data).hexdigest() != CONTRACT_SHA256:
        raise ValueError("Comparison contract digest mismatch")
    contract = json.loads(data)
    if tuple(row["id"] for row in contract["features"]) != language.FEATURES:
        raise ValueError("Feature contract differs from the Tavi runtime")
    if tuple(contract["alphabets"]["tavi_16_cv"]) != compact.ALPHABET:
        raise ValueError("CV alphabet contract differs from Tavi runtime")
    return contract


def lob_phrase(states, features, short):
    literals = [(sign, " ".join(filter(None, (spec.get("conversion"), spec["predicate"]))))
                for sign, spec in zip(states, features, strict=True) if sign]
    if short and any(sign == 1 for sign, _ in literals):
        ordered = sorted(literals, key=lambda pair: -pair[0])
        return ordered[0][1] + "".join(
            (" gi'e " if sign == 1 else " gi'enai ") + word for sign, word in ordered[1:])
    leaves = [word if sign == 1 else "na " + word for sign, word in literals]
    return "".join("ge " + leaf + " gi " for leaf in leaves[:-1]) + leaves[-1]


def encode(name, states, contract):
    if name.startswith("lojban-") and name.endswith(("-payload", "-utterance")):
        prefix = "ti " if name.endswith("-utterance") else ""
        return prefix + lob_phrase(states, contract["features"], name.startswith("lojban-short"))
    if name == "tavi-literal-payload":
        return language.encode(states)
    if name == "tavi-literal-utterance":
        return "da duku " + language.encode(states)
    if name.endswith("-fixed"):
        rank = compact.meaning_index(states)
        numbers = [compact.ALPHABET[(rank >> shift) & 15] for shift in (12, 8, 4, 0)]
    else:
        symbols = compact.encode(states)
        numbers = [symbols[pos:pos + 2] for pos in range(0, len(symbols), 2)]
    if name.startswith("lojban-"):
        digits = contract["alphabets"]["lojban_16_monosyllables"]
        return "".join(digits[compact.ALPHABET.index(word)] for word in numbers)
    return "".join(numbers)


def parser_mode(name):
    if name.endswith("-utterance"):
        return "utterance"
    if name.endswith("-payload"):
        return "payload"
    return "code"


def reference_syllable_count(message):
    # All registered words have single vowels or falling diphthongs as nuclei.
    # An apostrophe splits vowel runs, so it cannot be treated as a diphthong.
    nuclei = re.findall(r"[aeiou]+", message)
    if any(len(nucleus) > 1 and nucleus not in LOJBAN_DIPHTHONGS for nucleus in nuclei):
        raise ValueError(f"Vowel cluster outside the registered fragment: {message!r}")
    return len(nuclei)


def run_parser(html, wire):
    job = subprocess.run(
        ["node", str(HERE / "parse.mjs"), str(HERE / "contract.json"), str(html)],
        input=json.dumps(wire), capture_output=True, text=True, timeout=180, check=True)
    response = json.loads(job.stdout)
    if len(response) != len(wire):
        raise ValueError("Incomplete parser response")
    for request, row in zip(wire, response, strict=True):
        if row["status"] != "OK":
            continue
        message = request["message"]
        expected = reference_syllable_count(message)
        if row["syllables"] != expected:
            raise ValueError(f"Syllable count mismatch in {message!r}: AST {row['syllables']}, surface {expected}")
    return response


def decode_digits(digits, alphabet, fixed, subject):
    if not (1 <= len(digits) <= 4) or (fixed and len(digits) != 4):
        return {"status": "INVALID_CODE", "detail": "Unexpected digit count"}
    value = 0
    for digit in digits:
        value = 16 * value + alphabet.index(digit) + int(not fixed)
    try:
        signs = compact.from_index(value - int(not fixed))
    except ValueError:
        return {"status": "INVALID_CODE", "detail": "Unused codeword"}
    return {"status": "OK", "signs": signs, "subject": subject, "syllables": len(digits)}


def tavi_decode(name, message, subject):
    if name == "tavi-literal-payload":
        signs = language.decode(message)
        return {"status": "OK", "signs": signs, "subject": subject, "syllables": len(message) // 2}
    if name == "tavi-literal-utterance":
        act, target, word = message.split(" ")
        if (act, target) != ("da", "duku"):
            return {"status": "UNSUPPORTED_FRAGMENT"}
        return {"status": "OK", "signs": language.decode(word), "subject": subject,
                "syllables": 3 + len(word) // 2}
    if name == "tavi-compact":
        return {"status": "OK", "signs": compact.decode(message), "subject": subject,
                "syllables": len(message) // 2}
    return decode_digits([message[i:i + 2] for i in range(0, len(message), 2)],
                         compact.ALPHABET, True, subject)


def check_record(result, intended, gold, subject):
    if result["status"] != "OK":
        return result["status"], None
    signs = tuple(result["signs"])
    if result["subject"] != subject or signs != intended or signature(signs) != gold:
        return "MEANING_MISMATCH", None
    return "OK", result["syllables"]


def negative_controls(contract):
    # One codeword past the admissible rank, independently of textual syntax.
    unused = contract["alphabets"]["lojban_16_monosyllables"][-1] * 4
    return [
        ("syntax", "@", "payload", True, "SYNTAX_REJECTED"),
        ("wrong-connective", "ga xunre gi cukla", "payload", True, "UNSUPPORTED_FRAGMENT"),
        ("wrong-target", "da xunre", "utterance", True, "UNSUPPORTED_FRAGMENT"),
        ("wrong-place", "ti se gusni", "utterance", True, "UNSUPPORTED_FRAGMENT"),
        ("unbound-target", "xunre", "payload", False, "AMBIGUOUS"),
        ("unknown-digit", "pi", "code", True, "INVALID_CODE"),
        ("wrong-rank", unused, "code", True, "INVALID_CODE"),
        ("flipped-polarity", "na xunre", "payload", True, "MEANING_MISMATCH"),
        ("changed-scope", "na xunre gi'e cukla", "payload", True, "UNSUPPORTED_FRAGMENT"),
    ]


def assess(name, messages, decoded, gold, subject, rows):
    counts = Counter(dict.fromkeys(OUTCOMES, 0))
    syllables, byte_counts, seen, failures = Counter(), Counter(), set(), []
    for intended, message, result in zip(MEANINGS, messages, decoded, strict=True):
        status, cost = check_record(result, intended, gold[intended], subject)
        if message in seen:
            status = "DUPLICATE"
        seen.add(message)
        counts[status] += 1
        if rows is not None:
            rows.write(json.dumps({"candidate": name, "signs": intended, "message": message,
                                   "status": status, "decoded": result,
                                   "gold_signature_hex": f"{gold[intended]:064x}"}) + "\n")
        if status == "OK":
            syllables[cost] += 1
            byte_counts[len(message.encode("ascii"))] += 1
        elif len(failures) < 8:
            failures.append({"signs": intended, "message": message, "status": status, "decoded": result})
    success = counts["OK"]
    complete = success == len(MEANINGS)
    totals = {}
    for unit, histogram in (("syllables", syllables), ("ascii_bytes", byte_counts),
                            ("characters", byte_counts), ("framed_ascii_bytes",
                                                         Counter({n + 1: k for n, k in byte_counts.items()}))):
        total = sum(n * k for n, k in histogram.items())
        totals[unit] = {"total": total, "mean": round(total / success, 6) if success else None,
                        "max": max(histogram, default=None),
                        "histogram": {str(n): histogram[n] for n in sorted(histogram)}}
    return {"mode": parser_mode(name), "status": "ELIGIBLE" if complete else "INELIGIBLE",
            "success": success, "meaning_count": len(MEANINGS), "matching_world_cells": success * WORLDS,
            "counts": dict(counts), "successful_message_cost": totals, "failure_examples": failures,
            "messages_sha256": sha256(("\n".join(messages) + "\n").encode("ascii")).hexdigest()}


def compare(html, rows=None):
    contract = load_contract()
    subject = contract["subject"]["id"]
    names = [name for group in contract["classes"].values() for name in group]
    messages = {name: [encode(name, states, contract) for states in MEANINGS] for name in names}
    lojban = [name for name in names if name.startswith("lojban-")]
    wire = [{"message": message, "mode": parser_mode(name)} for name in lojban for message in messages[name]]
    controls = negative_controls(contract)
    wire.extend({"message": message, "mode": mode, "grounded": grounded}
                for _, message, mode, grounded, _ in controls)
    wire.extend({"message": message, "mode": mode} for message, mode, _ in SYLLABLE_CONTROLS)
    replies = iter(run_parser(html, wire))
    gold = {states: gold_signature(states) for states in MEANINGS}
    if len(set(gold.values())) != len(MEANINGS):
        raise ValueError("The oracle did not distinguish the registered meanings")
    candidates = {}
    alphabet = contract["alphabets"]["lojban_16_monosyllables"]
    for name in names:
        if name in lojban:
            decoded = [next(replies) for _ in MEANINGS]
            if parser_mode(name) == "code":
                decoded = [decode_digits(row["digits"], alphabet, name.endswith("-fixed"), subject)
                           if row["status"] == "OK" else row for row in decoded]
        else:
            decoded = [tavi_decode(name, msg, subject) for msg in messages[name]]
        candidates[name] = assess(name, messages[name], decoded, gold, subject, rows)

    negative = {}
    intended = (1, 0, 0, 0, 0, 0, 0, 0)
    for name, msg, mode, _, expected in controls:
        reply = next(replies)
        if mode == "code" and reply["status"] == "OK":
            reply = decode_digits(reply["digits"], alphabet, True, subject)
        status, _ = check_record(reply, intended, gold[intended], subject)
        negative[name] = {"message": msg, "expected": expected, "observed": status}
        if status != expected:
            raise ValueError(f"Negative control {name} returned {status}, expected {expected}")

    syllable_controls = {}
    for message, _, expected in SYLLABLE_CONTROLS:
        reading = next(replies)
        if reading["status"] != "OK" or reading["syllables"] != expected:
            raise ValueError(f"Syllable control failed: {message!r}")
        syllable_controls[message] = {"expected": expected, "observed": reading["syllables"]}

    rankings = {}
    for group, members in contract["classes"].items():
        scores = {name: candidates[name]["successful_message_cost"]["syllables"]["total"]
                  for name in members if candidates[name]["status"] == "ELIGIBLE"}
        best = min(scores.values(), default=None)
        rankings[group] = {"status": "BEST-OBSERVED" if scores else "NOT-ASSESSABLE", "best_total": best,
                           "winners": [name for name in members if scores.get(name) == best and name in scores]}
    lower = 16 + 2 * 256 + 3 * 4096 + 4 * (len(MEANINGS) - 4368)
    code_group = rankings["payload-code-16-monosyllables"]
    witnesses = [name for name in code_group["winners"] if code_group["best_total"] == lower
                 and candidates[name]["successful_message_cost"]["syllables"]["max"] == 4]
    proof = {"scope": "externally framed, 16 distinct monosyllabic digit symbols",
             "status": "CLASS-OPTIMAL" if witnesses else "BOUND-ONLY",
             "total_lower_bound": lower, "maximum_lower_bound": 4, "witnesses": witnesses,
             "construction": "Use every nonempty string of lengths 1 to 3 before filling length 4."}
    paths = ("research/lojban_tavi/compare.py", "research/lojban_tavi/parse.mjs", "research/tavi/compact.py",
             "research/tavi/language.py")
    return {"protocol": contract["protocol"], "design_id": contract["design_id"], "evidence": contract["evidence"],
            "contract_sha256": CONTRACT_SHA256, "parser": contract["parser"], "world_count": WORLDS,
            "meaning_count": len(MEANINGS), "candidates": candidates, "rankings": rankings,
            "code_bound": proof, "negative_controls": negative, "syllable_controls": syllable_controls,
            "sources": {name: {"sha256": sha256((ROOT / name).read_bytes()).hexdigest(),
                               "bytes": (ROOT / name).stat().st_size} for name in paths},
            "setup": {"shared_manifest_bytes": (HERE / "contract.json").stat().st_size,
                      "wasm_bytes": contract["parser"]["wasm_bytes"], "learning_cost": "NOT-MEASURED"}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("playground", type=Path)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--rows", type=Path, help="optional per-meaning evidence JSONL")
    args = cli.parse_args()
    try:
        with args.rows.open("w", encoding="utf8") if args.rows else nullcontext() as rows:
            result = compare(args.playground, rows)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        cli.exit(1, f"Comparison not assessable: {getattr(error, 'stderr', None) or error}\n")
    text = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if args.check:
        if text != (HERE / "results.json").read_text(encoding="utf8"):
            cli.exit(1, "Recalculated results differ\n")
        if any(row["status"] != "ELIGIBLE" for row in result["candidates"].values()):
            cli.exit(1, "One or more selected candidates failed the fidelity gate\n")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
