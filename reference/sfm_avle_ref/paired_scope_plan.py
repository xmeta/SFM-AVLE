"""Offline preregistration candidate for complete scope-choice development runs.

No network, no model invocation, no independently held-out evidence.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from . import paired_scope_choice as choice
from . import paired_scope_worlds as panel

PROTOCOL = "PAIR-SCOPE-EXECUTION-PLAN/0.1.0"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)+"\n").encode("utf-8")


def wire(payload):
    # Preserve question and option insertion order in the actual request body.
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(raw):
    return sha256(raw).hexdigest()


def build(mode):
    census, cases = choice.frozen(mode)
    rows = []
    for index, (case, gold) in enumerate(cases):
        payload = case["payload"]
        body = wire(payload)
        questions = payload["questions"]
        rows.append({
            "ordinal": index, "case_id": case["case_id"],
            "language": case["language"], "item_id": case["item_id"],
            "variant": case["variant"],
            "world": case.get("world_id", case.get("world_mask")),
            "payload_utf8": body.decode("utf-8"),
            "payload_sha256": digest(body),
            "question_order": list(questions),
            "option_order": {q:list(v["criteria"]) for q,v in questions.items()},
            "option_mapping": case["option_mapping"],
            "gold": gold,
        })
    worlds = ([{"id":k,"contrast":v.contrast,"masks":list(v.masks),
                "text":panel.world_text(k)} for k,v in panel.WORLDS.items()]
              if mode == choice.CONTRAST else
              [{"mask":m,"text":choice.world_text(m)} for m in choice.MASKS]
              if mode == choice.TRUTH else [])
    return {
        "protocol":PROTOCOL, "mode":mode, "choice_protocol":cases[0][0]["protocol_id"],
        "census_sha256":choice.CENSUS_PIN,
        "evidence_role":"PUBLIC-DEVELOPMENT", "certification_effect":"NONE",
        "execution_status":"NOT-RUN", "confirmation_status":"NOT-REGISTERED",
        "order":"AS-LISTED", "retry_policy":"NO-SELECTIVE-RETRY",
        "incomplete_policy":"NO-PARTIAL-COMPARISON",
        "scope_pairs":census["scope_pairs"], "negation_pairs":census["negation_pairs"],
        "clusters":{i["id"]:i["cluster"] for i in census["items"]},
        "world_tables": [list(t) for t in panel.TABLES] if mode==choice.CONTRAST else [],
        "worlds":worlds, "n_cases":len(rows), "cases":rows,
    }


def verify(raw, expected_digest, mode):
    require(isinstance(raw, bytes), "plan must be raw bytes")
    require(type(expected_digest) is str and len(expected_digest)==64
            and all(c in "0123456789abcdef" for c in expected_digest),
            "external SHA-256 required")
    require(digest(raw)==expected_digest, "registered plan digest mismatch")
    # Exact byte comparison with current deterministic construction rejects
    # even rehashed changes to gold, wire bytes, order, or world definitions.
    expected = build(mode)
    require(raw==encoded(expected), "plan differs from current frozen design")
    return {"mode":mode,"plan_sha256":expected_digest,
            "n_cases":len(expected["cases"]),
            "execution_status":"NOT-RUN","certification_effect":"NONE"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("generate","verify"))
    p.add_argument("mode",choices=choice.MODES)
    p.add_argument("--file",type=Path,required=True)
    p.add_argument("--sha256")
    a = p.parse_args()
    if a.command=="generate":
        require(a.sha256 is None,"generate does not accept a registered digest")
        raw = encoded(build(a.mode))
        with a.file.open("xb") as out:
            out.write(raw)
        print(digest(raw))
    else:
        print(json.dumps(verify(a.file.read_bytes(),a.sha256,a.mode),sort_keys=True))


if __name__=="__main__":
    main()
