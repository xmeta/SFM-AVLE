"""Public development v0.5.0 information-withholding panel (no inference)."""
from copy import deepcopy
import random
import re

from . import local_axis_pilot as prior

SEED = 2026120405
MASK = "[WITHHELD]"
N_PARENT = 144
N = 180
CAP = 5760
ARMS = frozenset(("en","ja","lojban","tavi","mini","ast","scope-2","scope-3","scope-4"))
ROLE = "latent-label-agreement"
TARGET = "\n\nAnswer only these targets, in this order: "
DECODE = "\n\nAssertions and option labels:\n"
TABLES = "\n\nWorld tables:\n"
ASSERTIONS = "\n\nAssertions:\n"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def mask_prompt(prompt, task):
    """Replace the entire informative context, not substrings of surfaces.

    The rules and target instruction are preserved byte-for-byte as text.
    Decode options are retained; no world IDs, tables or assertions survive
    the world context. Unknown layout fails closed.
    """
    require(type(prompt) is str and prompt.count(TARGET)==1, "target layout")
    context, target = prompt.split(TARGET)
    if task == "decode":
        require(context.count(DECODE)==1 and TABLES not in context, "decode layout")
        prefix, body = context.split(DECODE)
        lines = body.splitlines()
        require(len(lines)==4, "decode line census")
        options = []
        for i in range(2):
            require(lines[2*i].startswith(f"D{i+1}. ") and len(lines[2*i])>4, "decode surface")
            opt = lines[2*i+1]
            require(re.fullmatch(r"predicate: A=.+?, B=.+?; direction: A=.+?, B=.+?; scope: A=.+?, B=.+?; negation: A=.+?, B=.+", opt) is not None, "decode options")
            options.append(opt)
        result = prefix+DECODE+"\n".join(f"D{i+1}. {MASK}\n{opt}" for i,opt in enumerate(options))
    elif task == "world":
        require(context.count(TABLES)==1 and context.count(ASSERTIONS)==1, "world layout")
        prefix, body = context.split(TABLES)
        table, assertions = body.split(ASSERTIONS)
        require(table and "agent target sees helps" in table, "world tables")
        lines=assertions.splitlines()
        require(len(lines)==16, "world assertion census")
        for i,line in enumerate(lines):
            require(re.fullmatch(rf"W{i+1}\. w0[1-8]: .+",line) is not None,"world assertion layout")
        result=prefix+TABLES+MASK+ASSERTIONS+"\n".join(f"W{i+1}. {MASK}" for i in range(16))
    else:
        raise ValueError("unknown task")
    require(MASK not in prefix and MASK not in target, "unexpected existing mask")
    # Any candidate-rule mention of panel IDs, world IDs, or literal gold
    # strings is a potential leak. Reject rather than silently redact rules.
    require(not re.search(r"(?<!\w)(?:D[12]|W(?:[1-9]|1[0-6])|w0[1-8]|scope-(?:0[0-9]|1[0-5])|BAABABBA|TFFTFFTTTFFTFFTT)(?!\w)",prefix), "potential rule leakage")
    return result+TARGET+target


def build_requests(parent_plan):
    reqs=parent_plan["requests"]
    require(len(reqs)==N_PARENT and [r["sequence"] for r in reqs]==list(range(N_PARENT)), "parent sequence census")
    require({r["arm"] for r in reqs}==ARMS, "parent arm census")
    require(sum(r["wire"]["max_tokens"] for r in reqs)==4032,"parent budget")
    source=[r for r in reqs if r["mode"]=="batch"]
    require(len(source)==36, "matched source census")
    keys={(r["arm"],r["task"],r["constraint"]):r for r in source}
    require(len(keys)==36 and set(keys)=={(a,t,c) for a in ARMS for t in ("decode","world") for c in ("free","grammar")}, "matched condition census")
    tail=[]
    for r in source:
        task=r["task"]
        require(r["gold"]==("BAABABBA" if task=="decode" else "TFFTFFTTTFFTFFTT"), "latent labels changed")
        require(r["cell_indices"]==list(range(2 if task=="decode" else 16)), "matched order")
        free=keys[r["arm"],task,"free"]["wire"]
        grammar=keys[r["arm"],task,"grammar"]["wire"]
        require("grammar" not in free and {k:v for k,v in grammar.items() if k!="grammar"}==free, "parent grammar mismatch")
        alpha="AB" if task=="decode" else "TF"
        require(grammar.get("grammar")=="root ::= "+" ".join(["["+alpha+"]"]*len(r["gold"])), "grammar not symmetric")
        new=deepcopy(r)
        wire=new["wire"]
        require(len(wire["messages"])==1 and wire["messages"][0]["role"]=="user", "message census")
        wire["messages"][0]["content"]=mask_prompt(wire["messages"][0]["content"],task)
        raw=prior.old.encoded(wire)
        new.update(information="withheld", matched_sequence=r["sequence"], scoring_role=ROLE,
                   wire_sha256=prior.old.digest(raw),wire_utf8_bytes=len(raw),
                   surface_utf8_bytes=0)
        tail.append(new)
    random.Random(SEED).shuffle(tail)
    for i,r in enumerate(tail,N_PARENT):
        r["sequence"]=i
    result=deepcopy(reqs)+tail
    require(len(result)==N and sum(r["wire"]["max_tokens"] for r in result)==CAP,"extended budget")
    return result


def build_panel():
    parent=prior.build()
    result=deepcopy(parent)
    result.update(requests=build_requests(parent),completion_token_ceiling=CAP,
                  information_control={
                      "seed":SEED,"original_requests":N_PARENT,"withheld_requests":36,
                      "mask":MASK,"scoring_role":ROLE,
                      "surface_utf8_bytes": "zero informative assertion bytes; mask overhead counted in wire bytes",
                      "interpretation":"Hidden fixed labels are not answerable semantic questions. Agreement is a descriptive guessing/memory/position diagnostic, not semantic correctness.",
                      "limits":"Public labels, preserved rules and IDs, shorter context, and appended execution order remain confounded.",
                      "execution":"Individual approval required; not a substitute for #95/256."})
    return result
