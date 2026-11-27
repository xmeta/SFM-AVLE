"""PAIR-COMP: controlled two-clause, three-participant public-development corpus."""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

from . import SPEC_VERSION
from . import paired_corpus as base
from .cmr import canonicalize
from .decoder_trial import check_cmr, digest
from .contracts import validate_benchmark
from .util import canonical_json, sha256_json

CORPUS_ID = "PAIR-COMP/1.0.0"
GENERATOR_ID = "sfm-avle-pair-comp"
VERSION = "1.0.0"
LANGUAGES = {lang: f"PAIR-COMP-{lang.upper()}/1.0.0" for lang in base.LANGUAGES}
N = 96
COMMON = """Return one JSON envelope {"status":"ok","cmr":{...}} or {"status":"abstain"}.
The CMR object has schema "sfm-avle-cmr/v1", entities, propositions, critical_features.
Use exactly the three participants a,b,c as entities, each {"id":<participant id>,"type":"entity"}.
There are exactly two independent clauses. Use proposition id "p1" for the first clause
(predicate "see"), "p2" for the second clause (predicate "help").
Each proposition has arguments in order {"role":"agent","ref":<agent id>},
{"role":"theme","ref":<theme id>}. Include negated as a Boolean in EACH proposition,
including false for a positive clause. Include modality:"possible" ONLY in the proposition
whose clause expresses possibility; omit modality otherwise. Possibility applies only
to its own clause, including that clause's polarity. Do not spread it to the other clause.
critical_features contains "negation" iff at least one clause is negated, and
"modality" iff at least one clause is possible; list each feature once.
No extra propositions, fields or entities. No Markdown or explanatory text.
"""
RULES = {
    "ja": base.RULES["ja"] + "二つの独立した文を空白一つで連結する。可能性と否定は各文内だけに作用する。\n",
    "en": base.RULES["en"] + "Two independent sentences are joined by one space. Polarity and possibility are local to each sentence.\n",
    "mini": """Experimental compact relation language.
a,b,c are participant IDs. Each clause: AGENT PRED THEME POLARITY MODALITY.
Tokens are separated by one ASCII space. vek=see, lum=help.
+ means positive; - means negated. ! means asserted; ? means possible.
Join two independent clauses with space, vertical bar, space ( | ).
Polarity and possibility are local to each clause.
""",
}


def population():
    # 6 ordered first pairs x 2 second-role patterns x 4 polarity patterns
    # x 2 possibility allocations. All three participants are used.
    return itertools.product(itertools.permutations(base.ENTITIES, 2),
                             ("chain", "converge"), (False, True), (False, True), (1, 2))


def clauses(pair, pattern, neg1, neg2, possible_clause):
    a, b = pair
    if (a not in base.ENTITIES or b not in base.ENTITIES or a == b
            or pattern not in ("chain", "converge")
            or type(neg1) is not bool or type(neg2) is not bool
            or type(possible_clause) is not int or possible_clause not in (1, 2)):
        raise ValueError("outside PAIR-COMP population")
    c = next(x for x in base.ENTITIES if x not in pair)
    x, y = (b, c) if pattern == "chain" else (c, b)
    return ((a, b, "see", neg1, possible_clause == 1),
            (x, y, "help", neg2, possible_clause == 2))


def compose(parts):
    props = []
    for i, part in enumerate(parts, 1):
        p = dict(part["propositions"][0], id=f"p{i}")
        props.append(p)
    return {"schema": "sfm-avle-cmr/v1",
            "entities": [{"id": x, "type": "entity"} for x in base.ENTITIES],
            "propositions": props,
            "critical_features": (["negation"] if any(p["negated"] for p in props) else [])
                                 + ["modality"]}


def gold(*axes):
    return compose([base.cmr(*clause) for clause in clauses(*axes)])


def encode(lang, *axes):
    if lang not in LANGUAGES:
        raise ValueError("unknown language")
    return (" | " if lang == "mini" else " ").join(
        base.encode(lang, *clause) for clause in clauses(*axes))


def decode(lang, surface):
    """Clause parser using the existing fragment parser, not an independent gold audit."""
    if lang == "mini":
        parts = surface.split(" | ")
    elif lang == "ja":
        parts = surface.split(" ")
    elif lang == "en":
        head, sep, tail = surface.partition(". ")
        if not sep:
            raise ValueError("missing sentence separator")
        parts = [head + ".", tail]
    else:
        raise ValueError("unknown language")
    if len(parts) != 2:
        raise ValueError("exactly two clauses required")
    parsed = [base.decode(lang, part) for part in parts]
    p, q = [part["propositions"][0] for part in parsed]
    a, b = [x["ref"] for x in p["arguments"]]
    x, y = [x["ref"] for x in q["arguments"]]
    if (p["predicate"], q["predicate"]) != ("see", "help"):
        raise ValueError("clause predicate order")
    if set((a, b, x, y)) != set(base.ENTITIES) or b not in (x, y) or a in (x, y):
        raise ValueError("unsupported shared-participant pattern")
    if sum("modality" in prop for prop in (p, q)) != 1:
        raise ValueError("exactly one possible clause required")
    return compose(parsed)


def build():
    items, surfaces = [], {lang: [] for lang in LANGUAGES}
    for i, axes in enumerate(population()):
        (a, b), pattern, n1, n2, modal = axes
        item_id = f"pair-comp-{i:03d}"
        target = gold(*axes)
        check_cmr(target)
        items.append({"id": item_id, "family": "KNOWN", "cmr": target,
                      "text_surface": encode("en", *axes),
                      "tags": ["paired", "public-development", "two-clause"],
                      "novelty_class": "KNOWN",
                      "generation_axes": {"first_agent": a, "first_theme": b, "pattern": pattern,
                                          "negated_p1": n1, "negated_p2": n2, "possible_clause": modal}})
        for lang in LANGUAGES:
            surface = encode(lang, *axes)
            if canonical_json(canonicalize(decode(lang, surface))) != canonical_json(canonicalize(target)):
                raise ValueError("roundtrip mismatch: " + item_id)
            surfaces[lang].append({"item_id": item_id, "surface": surface})
    if len(items) != N or len({canonical_json(canonicalize(i["cmr"])) for i in items}) != N:
        raise ValueError("population mismatch")
    benchmark = {"schema": "sfm-avle-benchmark/v1", "spec_version": SPEC_VERSION,
                 "family": "KNOWN", "generator": f"{GENERATOR_ID}/{VERSION}",
                 "generator_id": GENERATOR_ID, "generator_version": VERSION, "seed": 0,
                 "benchmark_role": "PUBLIC-DEVELOPMENT", "split_id": "public-development",
                 "seed_commitment_sha256": None, "items": items}
    benchmark["content_sha256"] = sha256_json(benchmark)
    errors = validate_benchmark(benchmark)
    if errors:
        raise ValueError("; ".join(errors))
    raw = base.json_bytes(benchmark)
    files = {"benchmark.json": raw}
    lengths = []
    for lang, rows in surfaces.items():
        if len({r["surface"] for r in rows}) != N:
            raise ValueError("surface collision")
        files[f"{lang}-surfaces.json"] = base.json_bytes({
            "schema": "sfm-avle-decoder-surfaces/v1", "leu_id": LANGUAGES[lang],
            "benchmark_sha256": digest(raw), "items": rows})
        files[f"{lang}-specification.txt"] = (COMMON + "\n" + RULES[lang]).encode("utf-8")
        lengths.extend({"language": lang, "item_id": r["item_id"],
                        "utf8_bytes": len(r["surface"].encode("utf-8")),
                        "unicode_code_points": len(r["surface"])} for r in rows)
    files["corpus-report.json"] = base.json_bytes({
        "corpus_id": CORPUS_ID, "evidence_role": "PUBLIC-DEVELOPMENT", "certification_effect": "NONE",
        "items": N, "paired_surfaces": N*3, "languages": LANGUAGES,
        "population": {"ordered_first_pairs": 6, "shared_participant_patterns": 2,
                       "polarity_patterns": 4, "possibility_allocations": 2},
        "grammar_check": "SAME-AUTHOR-ROUNDTRIP-NOT-INDEPENDENT-GOLD-AUDIT",
        "score_status": "NOT-A-MODEL-EVALUATION", "length_diagnostics": lengths,
        "cost_scope": "surface only; bytes/code points, not tokens or C3",
        "limitations": ["Two independent clauses only; no logical connective, quantifier or discourse inference",
                        "Finite factorial census; no statistical inference",
                        "Increased structural complexity does not establish empirical difficulty",
                        "No independent gold audit, actual model trial, CVL or certification"]})
    files["manifest.json"] = base.json_bytes({
        "schema": "sfm-avle-paired-corpus-manifest/v1", "corpus_id": CORPUS_ID,
        "generator_source_sha256": digest(Path(__file__).read_bytes()),
        "dependency_source_sha256": digest(Path(base.__file__).read_bytes()),
        "files": {name: digest(data) for name, data in sorted(files.items())}})
    return files


def write_corpus(path):
    files = build()
    path.mkdir()
    for name, data in files.items():
        with (path / name).open("xb") as out:
            out.write(data)


def verify_corpus(path):
    expected = build()
    if path.is_symlink() or {p.name for p in path.iterdir()} != set(expected):
        raise ValueError("corpus file set mismatch")
    for name, data in expected.items():
        p = path / name
        if p.is_symlink() or not p.is_file() or p.read_bytes() != data:
            raise ValueError("corpus bytes mismatch: " + name)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("generate", "verify"))
    p.add_argument("--directory", required=True, type=Path)
    args = p.parse_args(argv)
    try:
        (write_corpus if args.command == "generate" else verify_corpus)(args.directory)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        p.error(str(exc))
    print(f"{CORPUS_ID}: {N} matched items / 3 arms / PUBLIC-DEVELOPMENT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
