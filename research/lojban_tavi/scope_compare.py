"""Matched assertion-only comparison for the registered typed scope fragment."""
import argparse
from hashlib import sha1, sha256
from itertools import permutations
import json
from pathlib import Path
import subprocess

from research.tavi import scope, scope_audit
from sfm_avle_ref import paired_scope

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "065bc334293ed6a7f0120b06b612720203a0dd72"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(data):
    return sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def surface(c, p, d, s, n, pair):
    lex = c["lexicon"]
    def token(category, value):
        return next(k for k, v in lex[category].items() if v == value)
    var = dict(zip("xy", pair, strict=True))
    words = list(lex["negation"]) if n else []
    for v in s:
        quant, domain = ("forall", "A") if v == "x" else ("exists", "B")
        words.extend((token("quantifiers", quant), var[v], *lex["restriction"],
                      token("domains", domain), lex["restriction_end"]))
    words.extend((lex["prenex_end"], var[d[0]], token("predicates", p), var[d[1]]))
    return " ".join(words)


def evaluate(ir, domains, relations):
    """Recursive evaluation of decoded axes, not of intended row."""
    require(ir["act"] == "assert", "wrong act")
    p, d, s, n = (ir[k] for k in ("predicate", "direction", "scope", "negated"))
    require(p in ("see", "help") and d in ("xy", "yx") and s in ("xy", "yx")
            and type(n) is bool, "bad decoded axes")
    env = {}
    def rec(i):
        if i == 2:
            return relations[p, env[d[0]], env[d[1]]]
        v = s[i]
        values = []
        for obj in domains["A" if v == "x" else "B"]:
            env[v] = obj
            values.append(rec(i + 1))
        return all(values) if v == "x" else any(values)
    result = rec(0)
    return not result if n else result


def cost(messages):
    return {"denominator": len(messages),
            "syllables_total": sum(sum(ch in "aeiou" for ch in m) -
                                   sum(w.count(d) for w in m.split() for d in ("ai","au","ei","oi"))
                                   for m in messages),
            "ascii_bytes_total": sum(len(m.encode("ascii")) for m in messages)}


def run(playground):
    raw = (HERE / "scope_contract.json").read_bytes()
    require(blob(raw) == PIN, "scope contract changed")
    c = json.loads(raw)
    for parent in (c["parent"], c["tavi"]):
        require(blob((ROOT / parent["path"]).read_bytes()) == parent["blob"], "parent changed")
    tc = json.loads((ROOT / c["tavi"]["path"]).read_bytes())
    rows = paired_scope.build()["items"]
    pairs = list(permutations(c["lexicon"]["variables"], 2))
    canonical = tuple(c["census"]["canonical_lojban"])
    tp = tuple(c["census"]["canonical_tavi"])
    cases = []
    for row in rows:
        p,d,s,n = paired_scope.axes(row["ast"])
        for pair in pairs:
            cases.append((surface(c,p,d,s,n,pair), (p,d,s,n), pair, row["world_truth"]))
    require(len(cases) == 96 and len({x[0] for x in cases}) == 96, "census collision")
    good = surface(c,"see","xy","xy",False,canonical)
    invalid = {
        "duplicate binder": good.replace("su'o de", "su'o da"),
        "unbound body": good[:-2] + "di",
        "repeated body argument": good[:-2] + "da",
        "wrong quantifier": good.replace("ro da", "su'o da"),
        "wrong domain": good.replace("ko'e", "ko'a"),
        "missing restriction": good.replace("poi ke'a cmima ko'a ku'o ", ""),
        "wrong predicate": good.replace("viska", "prami"),
        "extra token": good + " da",
        "invalid whitespace": good.replace("ro da", "ro  da"),
        "joined universal binder": good.replace("ro da", "roda", 1),
        "joined existential binder": good.replace("su\'o de", "su\'ode", 1),
        "joined outer negation": ("na ku " + good).replace("na ku", "naku", 1),
        "unsupported question": "xu " + good,
    }
    messages = [x[0] for x in cases] + list(invalid.values())
    proc = subprocess.run(["node", str(HERE/"parse_scope.mjs"), str(HERE/"scope_contract.json"),
                           str(playground)], input=json.dumps(messages), text=True,
                          capture_output=True, check=True, timeout=120)
    observations = json.loads(proc.stdout)
    require(len(observations) == len(messages), "parser response count")
    decoded = {}
    matched_l, matched_t = [], []
    cells = matched_cells = 0
    for (msg, axes, pair, gold), ir in zip(cases, observations[:len(cases)], strict=True):
        p,d,s,n = axes
        expected = dict(status="OK", act="assert", predicate=p, direction=d, scope=s, negated=n)
        require(ir == expected, f"surface mismatch: {msg}: {ir}")
        require(gold == [scope_audit.oracle(s,n,m) for m in range(16)], "oracle disagreement")
        decoded[(axes,pair)] = ir
        if pair == canonical:
            matched_l.append(msg)
            tmsg = scope_audit.registered_surface(tc,"assert",p,d,s,n,tp)
            require(scope.decode(tmsg) == ("assert",p,d,s,n), "Tavi structure mismatch")
            matched_t.append(tmsg)
        for mask in range(16):
            w = scope_audit.world(p,d,mask)
            require(evaluate(ir,scope_audit.DOMAINS,w) == gold[mask], "Lojban truth mismatch")
            cells += 1
            if pair == canonical:
                require(scope.interpret(tmsg,scope_audit.DOMAINS,w) == ("assert",gold[mask]),
                        "Tavi truth mismatch")
                matched_cells += 1
    controls = {}
    for name, ir in zip(invalid, observations[len(cases):], strict=True):
        require(ir["status"] in ("SYNTAX_REJECTED","PARTIAL_CONSUMPTION","UNSUPPORTED_FRAGMENT"),
                f"unexpected control result: {name}: {ir}")
        controls[name] = ir["status"]
    contrast_cells = dict.fromkeys(("predicate","direction","scope","negation"),0)
    contrast_changes = dict.fromkeys(contrast_cells, 0)
    for row in rows:
        p,d,s,n = paired_scope.axes(row["ast"])
        flips = {"predicate":("help" if p=="see" else "see",d,s,n),
                 "direction":(p,d[::-1],s,n), "scope":(p,d,s[::-1],n),
                 "negation":(p,d,s,not n)}
        for kind, axes in flips.items():
            p2,d2,s2,n2 = axes
            ir = decoded[(axes,canonical)]
            for mask in range(16):
                w = scope_audit.world(p,d,mask)
                alt = mask if (p,d)==(p2,d2) else mask ^ 15
                observed = evaluate(ir,scope_audit.DOMAINS,w)
                require(observed == scope_audit.oracle(s2,n2,alt), "contrast mismatch")
                contrast_cells[kind] += 1
                contrast_changes[kind] += int(observed != row["world_truth"][mask])
    require((cells,matched_cells,len(matched_l),len(matched_t))==(1536,256,16,16),
            "denominator mismatch")
    return {"contract_sha256":sha256(raw).hexdigest(),"protocol":c["id"],
            "lojban_surfaces":96,"lojban_matching_cells":cells,
            "matched_assertion_cells_per_candidate":matched_cells,
            "cost":{"lojban":cost(matched_l),"tavi":cost(matched_t)},
            "contrast_cells":contrast_cells,"contrast_truth_changes":contrast_changes,
            "out_of_register_controls":controls,
            "questions":"NOT-RUN","participants":"NOT-MEASURED",
            "learning":"NOT-MEASURED","lvl":"NOT-RUN","certification_effect":"NONE"}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("playground",type=Path)
    print(json.dumps(run(cli.parse_args().playground),sort_keys=True,indent=2))
