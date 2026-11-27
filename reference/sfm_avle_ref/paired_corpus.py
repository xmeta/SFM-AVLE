"""Paired public development corpus, not a validated natural-language benchmark."""
from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path

from . import SPEC_VERSION
from .cmr import canonicalize
from .decoder_trial import digest, parse_json
from .util import canonical_json, sha256_json

CORPUS_ID = "PAIR-REL/1.0.0"
GENERATOR_ID = "sfm-avle-pair-rel"
VERSION = "1.0.0"
ENTITIES = ("a", "b", "c")
PREDICATES = ("see", "help")
LANGUAGES = {"ja": "PAIR-REL-JA/1.0.0", "en": "PAIR-REL-EN/1.0.0", "mini": "PAIR-REL-MINI/1.0.0"}
NAMES = {"en": {"a": "Aki", "b": "Beni", "c": "Chika"},
         "ja": {"a": "アキ", "b": "ベニ", "c": "チカ"},
         "mini": {"a": "a", "b": "b", "c": "c"}}
JA_VERBS = {"see": ("見る", "見ない"), "help": ("助ける", "助けない")}
MINI_VERBS = {"see": "vek", "help": "lum"}

# Common output instructions are identical across arms; only the language rules differ.
COMMON = """Return one JSON envelope {"status":"ok","cmr":{...}} or {"status":"abstain"}.
The CMR object has schema "sfm-avle-cmr/v1", entities, propositions, critical_features.
Use exactly the two participants as entities, each {"id":<participant id>,"type":"entity"}.
Use one proposition with id "p", predicate "see" or "help", arguments in this order:
{"role":"agent","ref":<agent id>}, {"role":"theme","ref":<theme id>}.
Include negated as a Boolean. Include modality:"possible" only for possibility,
omit modality otherwise. Possibility has scope over the entire proposition, including negation.
critical_features is the array containing "negation" iff negated, and "modality" iff possible.
No extra propositions, fields, or entities. No Markdown or explanatory text.
"""
RULES = {
    "en": """Controlled English fragment (not unrestricted English).
Aki=a, Beni=b, Chika=c. The first participant is the agent, the second is the theme.
The positive verbs sees/helps denote see/help. "does not see"/"does not help" negate them.
"It is possible that" marks possibility of the following entire proposition; otherwise it is asserted.
The final period is punctuation only.
""",
    "ja": """制御日本語の限定文法（一般の日本語全体ではない）。
アキ=a、ベニ=b、チカ=c。「が」の前の参加者がagent、「を」の前の参加者がtheme。
見る=see、助ける=help、見ない・助けないはそれぞれ否定。
「可能性がある」は否定を含む命題全体の可能性を表す。ない場合は断定。
末尾の句点は意味を変えない。
""",
    "mini": """Experimental compact relation language.
a,b,c are participant IDs. Grammar: AGENT PRED THEME POLARITY MODALITY
Tokens are separated by a single ASCII space. vek=see, lum=help.
+ means positive; - means negated. ! means asserted; ? means possible.
Possibility applies to the whole proposition, including polarity.
""",
}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def population():
    return itertools.product(itertools.permutations(ENTITIES, 2), PREDICATES, (False, True), (False, True))


def cmr(agent, theme, predicate, negated, possible):
    prop = {"id": "p", "predicate": predicate, "arguments": [
        {"role": "agent", "ref": agent}, {"role": "theme", "ref": theme}], "negated": negated}
    if possible:
        prop["modality"] = "possible"
    return {"schema": "sfm-avle-cmr/v1",
            "entities": [{"id": x, "type": "entity"} for x in sorted((agent, theme))],
            "propositions": [prop],
            "critical_features": (["negation"] if negated else []) + (["modality"] if possible else [])}


def encode(lang, agent, theme, predicate, negated, possible):
    if lang not in LANGUAGES or agent not in ENTITIES or theme not in ENTITIES or agent == theme or predicate not in PREDICATES or type(negated) is not bool or type(possible) is not bool:
        raise ValueError("outside paired relation fragment")
    a, b = NAMES[lang][agent], NAMES[lang][theme]
    if lang == "en":
        verb = ("does not " + predicate) if negated else {"see": "sees", "help": "helps"}[predicate]
        return ("It is possible that " if possible else "") + f"{a} {verb} {b}."
    if lang == "ja":
        return f"{a}が{b}を{JA_VERBS[predicate][int(negated)]}" + ("可能性がある" if possible else "") + "。"
    return f"{a} {MINI_VERBS[predicate]} {b} {'-' if negated else '+'} {'?' if possible else '!'}"


def decode(lang, surface):
    """Same-author grammar check; not independent human annotation or an LLM result."""
    if lang == "en":
        m = re.fullmatch(r"(It is possible that )?(Aki|Beni|Chika) (sees|helps|does not see|does not help) (Aki|Beni|Chika)\.", surface)
        if not m:
            raise ValueError("outside English fragment")
        modal, a, verb, b = m.groups()
        pred, neg = {"sees": ("see", False), "helps": ("help", False),
                     "does not see": ("see", True), "does not help": ("help", True)}[verb]
        poss = bool(modal)
    elif lang == "ja":
        m = re.fullmatch(r"(アキ|ベニ|チカ)が(アキ|ベニ|チカ)を(見る|見ない|助ける|助けない)(可能性がある)?。", surface)
        if not m:
            raise ValueError("outside Japanese fragment")
        a, b, verb, modal = m.groups()
        pred, neg = {"見る": ("see", False), "見ない": ("see", True),
                     "助ける": ("help", False), "助けない": ("help", True)}[verb]
        poss = bool(modal)
    elif lang == "mini":
        m = re.fullmatch(r"([abc]) (vek|lum) ([abc]) ([+-]) ([!?])", surface)
        if not m:
            raise ValueError("outside compact fragment")
        a, verb, b, polarity, modal = m.groups()
        pred, neg, poss = {"vek": "see", "lum": "help"}[verb], polarity == "-", modal == "?"
    else:
        raise ValueError("unknown language")
    inverse = {name: ident for ident, name in NAMES[lang].items()}
    if a == b:
        raise ValueError("identical participant IDs")
    return cmr(inverse[a], inverse[b], pred, neg, poss)


def build():
    items, surfaces = [], {lang: [] for lang in LANGUAGES}
    for i, ((a, b), p, n, m) in enumerate(population()):
        ident = f"pair-rel-{i:03d}"
        gold = cmr(a, b, p, n, m)
        items.append({"id": ident, "family": "KNOWN", "cmr": gold,
                      "text_surface": encode("en", a, b, p, n, m),
                      "tags": ["paired", "public-development", "controlled-fragment"],
                      "novelty_class": "KNOWN",
                      "generation_axes": {"agent": a, "theme": b, "predicate": p, "negated": n, "modality": "possible" if m else "asserted"}})
        for lang in LANGUAGES:
            surface = encode(lang, a, b, p, n, m)
            if canonical_json(canonicalize(decode(lang, surface))) != canonical_json(canonicalize(gold)):
                raise ValueError(f"roundtrip mismatch: {lang}/{ident}")
            surfaces[lang].append({"item_id": ident, "surface": surface})
    if len(items) != 48 or len({canonical_json(canonicalize(i["cmr"])) for i in items}) != 48:
        raise ValueError("population contract mismatch")
    benchmark = {"schema": "sfm-avle-benchmark/v1", "spec_version": SPEC_VERSION,
                 "family": "KNOWN", "generator": f"{GENERATOR_ID}/{VERSION}", "generator_id": GENERATOR_ID,
                 "generator_version": VERSION, "seed": 0, "benchmark_role": "PUBLIC-DEVELOPMENT",
                 "split_id": "public-development", "seed_commitment_sha256": None, "items": items}
    benchmark["content_sha256"] = sha256_json(benchmark)
    raw = json_bytes(benchmark)
    files = {"benchmark.json": raw}
    cost_rows = []
    for lang, rows in surfaces.items():
        if len({r["surface"] for r in rows}) != 48:
            raise ValueError(f"surface collision: {lang}")
        files[f"{lang}-surfaces.json"] = json_bytes({"schema": "sfm-avle-decoder-surfaces/v1",
                    "leu_id": LANGUAGES[lang], "benchmark_sha256": digest(raw), "items": rows})
        files[f"{lang}-specification.txt"] = (COMMON + "\n" + RULES[lang]).encode("utf-8")
        cost_rows.extend({"language": lang, "item_id": r["item_id"], "utf8_bytes": len(r["surface"].encode("utf-8")),
                          "unicode_code_points": len(r["surface"])} for r in rows)
    files["corpus-report.json"] = json_bytes({
        "corpus_id": CORPUS_ID, "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
        "items": 48, "languages": LANGUAGES, "paired_surfaces": 144,
        "population": {"ordered_distinct_participants": 6, "predicates": 2, "polarity": 2, "modality": 2},
        "grammar_check": "SAME-AUTHOR-ROUNDTRIP-NOT-INDEPENDENT-GOLD-AUDIT",
        "score_status": "NOT-A-MODEL-EVALUATION",
        "length_diagnostics": cost_rows, "cost_scope": "surface only; bytes/code points, not graphemes/tokens/C3",
        "limitations": ["Controlled fragments only; no whole-language inference",
                        "Finite factorial census; no statistical inference",
                        "No independent annotation, actual LLM trial, CVL promotion or certification",
                        "Prompt/learning cost and tokenizer differences not measured"]})
    files["manifest.json"] = json_bytes({"schema": "sfm-avle-paired-corpus-manifest/v1",
                    "corpus_id": CORPUS_ID, "generator_source_sha256": digest(Path(__file__).read_bytes()),
                    "files": {name: digest(value) for name, value in sorted(files.items())}})
    return files


def write_corpus(path):
    files = build()
    path.mkdir()
    for name, data in files.items():
        with (path / name).open("xb") as stream:
            stream.write(data)


def verify_corpus(path):
    expected = build()
    if {p.name for p in path.iterdir()} != set(expected):
        raise ValueError("corpus file set mismatch; use original fresh corpus directory")
    for name, data in expected.items():
        if (path / name).read_bytes() != data:
            raise ValueError(f"corpus bytes mismatch: {name}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("generate", "verify"))
    parser.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            write_corpus(args.directory)
        else:
            verify_corpus(args.directory)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(f"{CORPUS_ID}: 48 matched items / 3 controlled fragments / PUBLIC-DEVELOPMENT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
