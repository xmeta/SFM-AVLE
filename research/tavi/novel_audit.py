"""Replay independently registered finite primitive introduction and query perturbations."""
from dataclasses import asdict
from hashlib import sha1, sha256
from itertools import product
import json
from pathlib import Path

from research.tavi import novel

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "ee907be129869ac7fa2709605ccda4ef4b0911ec"


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def reject(call, detail):
    try:
        call()
    except ValueError:
        return
    raise ValueError("accepted invalid control: " + detail)


def measure(messages):
    return {"messages": len(messages), "syllables": sum(len(m.replace(" ", "")) // 2 for m in messages),
            "ascii_bytes": sum(len(m.encode("ascii")) for m in messages),
            "framing_bytes": len(messages)}


def expected(fields, values, context):
    a, obj, name, sign = fields
    polarity = context["polarity"][sign]
    return {"act": context["acts"][a], "object": obj, "name": name,
            "polarity": polarity, "extension": values,
            "truth": values[context["objects"].index(obj)] == polarity}


def run():
    raw = (HERE / "novel_contract.json").read_bytes()
    require(blob(raw) == PIN, "contract changed")
    c = json.loads(raw)
    for path, pin in c["parents"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    ctx = c["context"]
    require((tuple(ctx["objects"]), tuple(ctx["names"]), ctx["truth"], ctx["acts"], ctx["polarity"])
            == (novel.OBJECTS, novel.NAMES, novel.BITS, novel.ACTS, novel.POLARITY),
            "candidate inventory mismatch")
    names = ctx["names"]
    queries = list(product(ctx["acts"], ctx["objects"], ctx["polarity"], names))
    fields = [(a,o,name,s) for a,o,s,name in queries]
    vocabulary = sorted(set(ctx["acts"]) | set(ctx["objects"]) | set(names) | set(ctx["polarity"]))
    prefixes = c["census"]["cost_reuse_prefixes"]
    totals = {str(k): {mode: dict.fromkeys(("messages","syllables","ascii_bytes","framing_bytes"),0)
                       for mode in ("reuse","inline")} for k in prefixes}
    mutations = dict.fromkeys(("attempted","rejected","accepted_exact","accepted_different","truth_changed"),0)
    matches = 0
    sessions = 0
    for masks in product(range(16), repeat=2):
        sessions += 1
        values = {name: tuple(bool(m & (1 << i)) for i in range(4))
                  for name,m in zip(names,masks,strict=True)}
        bit_token = {v:k for k,v in ctx["truth"].items()}
        suffix = {name:" ".join(bit_token[v] for v in bits) for name,bits in values.items()}
        receiver = novel.Receiver()
        require(receiver.snapshot() == {}, "receiver not empty")
        reuse, inline_messages = [], []
        seen = set()
        for index, f in enumerate(fields, 1):
            name = f[2]
            message = " ".join(f)
            if name not in seen:
                before = receiver.snapshot()
                reject(lambda: receiver.query(message), "before definition")
                require(receiver.snapshot() == before, "rejected query changed state")
                declaration = "do " + name + " " + suffix[name]
                receiver.define(declaration)
                reuse.append(declaration)
                seen.add(name)
            reuse.append(message)
            inline_message = message + " " + suffix[name]
            inline_messages.append(inline_message)
            gold = expected(f, values[name], ctx)
            require(asdict(receiver.query(message)) == gold, "reuse fidelity")
            require(asdict(novel.inline(inline_message)) == gold, "inline fidelity")
            require(receiver.snapshot() == {k:values[k] for k in seen}, "state mismatch")
            matches += 1
            if index in prefixes:
                for mode,msgs in (("reuse",reuse),("inline",inline_messages)):
                    for key,v in measure(msgs).items():
                        totals[str(index)][mode][key] += v
        # Mutations run only after both names are installed; no query-order asymmetry.
        for f in fields:
            gold = expected(f, values[f[2]], ctx)
            allowed = (ctx["acts"],ctx["objects"],names,ctx["polarity"])
            for pos in range(4):
                for token in vocabulary:
                    if token == f[pos]:
                        continue
                    mutated = list(f)
                    mutated[pos] = token
                    message = " ".join(mutated)
                    mutations["attempted"] += 1
                    if token not in allowed[pos]:
                        before = receiver.snapshot()
                        reject(lambda: receiver.query(message), "out-of-position token")
                        require(receiver.snapshot() == before, "rejected mutation changed state")
                        mutations["rejected"] += 1
                    else:
                        intended = expected(mutated,values[mutated[2]],ctx)
                        got = asdict(receiver.query(message))
                        require(got == intended, "accepted mutation IR mismatch")
                        key = "accepted_exact" if got == gold else "accepted_different"
                        mutations[key] += 1
                        mutations["truth_changed"] += int(got["truth"] != gold["truth"])
        require(receiver.snapshot() == values, "queries changed state")
    require((sessions,matches)==(256,8192), "denominator mismatch")
    require(mutations["attempted"] == matches * 4 * (len(vocabulary)-1), "mutation denominator")
    require(mutations["attempted"] == mutations["rejected"] + mutations["accepted_exact"]
            + mutations["accepted_different"], "mutation partition")
    controls = {}
    receiver = novel.Receiver()
    valid = "do ze va vi va vi"
    for label,msg in {
        "bad marker":"da ze va vi va vi", "unknown name":"do za va vi va vi",
        "short definition":"do ze va vi va", "long definition":"do ze va vi va vi va",
        "bad bit":"do ze va vi va za", "double space":"do  ze va vi va vi",
        "leading space":" do ze va vi va vi",
    }.items():
        reject(lambda: receiver.define(msg), label)
        require(receiver.snapshot()=={}, "failed definition modified state")
        controls[label] = "REJECTED"
    reject(lambda: receiver.query("da duku ze pa"), "before definition")
    require(receiver.snapshot() == {}, "rejected query changed empty state")
    controls["before definition"] = "REJECTED"
    receiver.define(valid)
    for label,msg in {"same redefinition":valid,"different redefinition":"do ze vi va vi va"}.items():
        reject(lambda: receiver.define(msg),label)
        require(receiver.snapshot()=={"ze":(True,False,True,False)}, "redefinition changed state")
        controls[label] = "REJECTED"
    for label,msg in {"unknown object":"da duzu ze pa","unknown query name":"da duku za pa",
                      "undefined other name":"da duku zu pa","short query":"da duku ze",
                      "long query":"da duku ze pa va","bad polarity":"da duku ze va",
                      "trailing space":"da duku ze pa "}.items():
        before = receiver.snapshot()
        reject(lambda: receiver.query(msg),label)
        require(receiver.snapshot() == before, "rejected query changed state")
        controls[label] = "REJECTED"
    for label,msg in {"inline incomplete":"da duku ze pa va vi va",
                      "inline wrong bit":"da duku ze pa va vi va za",
                      "inline unknown object":"da duzu ze pa va vi va vi"}.items():
        reject(lambda: novel.inline(msg),label)
        controls[label] = "REJECTED"
    require(receiver.snapshot()=={"ze":(True,False,True,False)}, "failed query changed state")
    return {"protocol":c["id"],"contract_sha256":sha256(raw).hexdigest(),
            "sessions":sessions,"query_pairs":matches,"matched_per_candidate":matches,
            "definition_messages_full_sessions":sessions*2,"prefix_cost_totals":totals,
            "reuse_query_perturbations":mutations,"invalid_controls":controls,
            "novelty":"explicit new finite extension; prior eight attributes identical",
            "lojban":"NOT-RUN","learning":"NOT-MEASURED","audio":"NOT-MEASURED",
            "certification_effect":"NONE"}


if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
