"""Unadopted prospective nine-surface packet/score bridge, offline only.

No runtime, transport, private sample generation, execution approval or
scientific admission. An external sample and external oracle are separate
inputs; byte commitments establish consistency, not independence or timing.
"""
from itertools import product
from collections import Counter
from pathlib import Path
import json
import random
import sys

from . import local_information_e1_evidence_gate as gate
from . import local_information_holdout_candidate as abstract

pub = gate.pub
runner = gate.runner
AXES = ("predicate", "direction", "scope", "negation")
MEANINGS = tuple(product(range(2), repeat=4))
ARMS = gate.design.ARMS
SCHEMA = "PROSPECTIVE-NINE-SURFACE/1"
V16_PIN = "4a9803685cc221bc962204917afad0f50307ab521432cce07a2d38ad02d9c1c9"
V16_INVENTORY_PIN = "24ad7e2a19f2ac6a6d65c8b650166247e99d7c5b01e832741ce0b6204b1578f4"
CAP = 2*1024*1024
LABELS = (("see", "help"), ("agent A, target B", "agent B, target A"),
          ("forall A then exists B", "exists B then forall A"),
          ("not negated", "whole assertion negated"))


def require(ok):
    if not ok:
        raise ValueError("prospective packet contract mismatch")


def exact_json(raw, cap=CAP):
    require(type(raw) is bytes and 0<len(raw)<=cap)
    data = pub.strict_json(raw)
    require(pub.encoded(data)==raw)
    return data


def sha(raw):
    return pub.metadata(raw)["sha256"]


def axes(i):
    p,d,s,n=MEANINGS[i]
    return ("see" if not p else "help","xy" if not d else "yx",
            "xy" if not s else "yx",bool(n))


def sample(raw):
    s=exact_json(raw,8192)
    require(type(s) is dict and set(s)=={"schema","worlds","decode_groups","world_orders"}
            and s["schema"]==SCHEMA)
    w,g,o=s["worlds"],s["decode_groups"],s["world_orders"]
    require(type(w) is list and len(w)==2 and all(type(x) is list and len(x)==4
            and all(type(v) is int and 0<=v<16 for v in x) for x in w)
            and w[0]!=w[1])
    # Reject the eight exact fixed public worlds; not a test for contamination.
    public_worlds=runner.old.matched.worlds.WORLDS
    require(all(tuple(x) not in {v.masks for v in public_worlds.values()} for x in w))
    require(type(g) is list and len(g)==2 and all(type(x) is list and len(x)==4
            and all(type(i) is int and 0<=i<16 for i in x) for x in g)
            and len(set(g[0]+g[1]))==8)
    require(all(sum(MEANINGS[i][a] for i in group)==2 for group in g for a in range(4)))
    require(all(i^15==j for i,j in zip(*g)))
    require(type(o) is list and len(o)==2 and all(type(x) is list and len(x)==16
            and all(type(i) is int for i in x) and set(x)==set(range(16)) for x in o))
    truth=[[abstract.truth(world,m) for m in MEANINGS] for world in w]
    require(all(truth[0][i]!=truth[1][j] for i,j in zip(*o)))
    # Every minimal pair of meanings must distinguish in at least one world.
    for a in range(4):
        bit=8>>a
        require(all(any(t[i]!=t[i^bit] for t in truth)
                    for i in range(16) if not i&bit))
    return s


def world_text(masks):
    lines=["World: A={A0,A1}; B={B0,B1}. Each row gives both relations for the ordered",
           "pair (agent, target). 1 means true and 0 means false. Unlisted pairs are false.",
           "agent target sees helps"]
    for d,i,j in product(range(2),repeat=3):
        a,b=f"A{i}",f"B{j}"
        if d: a,b=b,a
        bit=1<<(2*i+j)
        lines.append(f"{a} {b} {int(bool(masks[d]&bit))} {int(bool(masks[2+d]&bit))}")
    return "\n".join(lines)


def _sources():
    p,*_=gate.fixed()
    _,_,rows=runner.old.matched.prepare()
    by={tuple(r["meaning"][1:]):r for r in rows}
    require(len(by)==16 and set(by)=={axes(i) for i in range(16)})
    surfaces={arm:[json.dumps(by[axes(i)]["ast"],sort_keys=True,separators=(",",":"))
                   if arm=="ast" else by[axes(i)]["surfaces"][arm] for i in range(16)]
              for arm in ARMS}
    require(all(len(set(v))==16 for v in surfaces.values()))
    templates={}
    for q in p["requests"][:144]:
        if q["task"]=="world" and q["mode"]=="batch" and q["constraint"]=="free":
            arm=q["arm"]; wire=q["wire"]; prompt=wire["messages"][0]["content"]
            rules=prompt.split("\n\nRules:\n",1)[1].split("\n\nWorld tables:\n",1)[0]
            templates[arm]=(wire,rules)
    require(set(templates)==set(ARMS))
    return surfaces,templates


def _conditions():
    c=[(task,b,m,o) for task in ("decode","world") for b,m,o in product(range(2),repeat=3)]
    c += [("latent",b,m,0) for b,m in product(range(2),repeat=2)]
    random.Random(2026120408).shuffle(c)
    require(len(c)==20 and any(x[0]=="latent" for x in c[:10]))
    return [(ARMS[(a+k)%9],*condition) for k,condition in enumerate(c) for a in range(9)]


def _indices(s,task,b,o):
    indices=s["decode_groups" if task=="decode" else "world_orders"][b]
    return list(reversed(indices)) if o else list(indices)


def execution(sample_raw):
    """Compile bounded external sample input to a gold-free wire packet.

    No oracle, gold, sample IDs, secret salt, answer digests or scoring key
    are serialized in this packet. The world and assertion themselves must
    of course be visible to the evaluator. No actual sending function exists.
    """
    s=sample(sample_raw)
    surfaces,templates=_sources()
    rows=[]
    common=runner.parent.prior.parent.COMMON
    for seq,(arm,task,b,m,o) in enumerate(_conditions()):
        indices=_indices(s,task,b,o)
        texts=[surfaces[arm][i] for i in indices]
        template,rules=templates[arm]
        if task=="decode":
            rules=rules.replace("Variables are bound; use the complete supplied world.","Variables are bound.")
            options="; ".join(axis+": A="+labels[m]+", B="+labels[1-m]
                             for axis,labels in zip(AXES,LABELS))
            body="Assertions and option labels:\n"+"\n".join(f"{i+1}. {v}" for i,v in enumerate(texts))
            body+="\n"+options+"\nDecode the four attributes of each assertion in order predicate, direction, scope, negation."
            instruction=" Return exactly 16 consecutive uppercase A/B characters, no spaces or explanation."
        else:
            table=world_text(s["worlds"][b]) if task=="world" else "[WITHHELD]"
            if task=="latent": texts=["[WITHHELD]"]*16
            body="World table:\n"+table+"\n\nAssertions:\n"+"\n".join(f"{i+1}. {v}" for i,v in enumerate(texts))
            labels="FT" if not m else "TF"
            body+=f"\nEvaluate each assertion in the supplied world. Use {labels[0]} for false and {labels[1]} for true."
            instruction=" Return exactly 16 consecutive uppercase T/F characters, no spaces or explanation."
        prompt=common+"\n\nRules:\n"+rules+"\n\n"+body+"\nAnswer in the listed order."+instruction
        wire={**template,"max_tokens":32,"messages":[{"role":"user","content":prompt}]}
        raw=pub.encoded(wire)
        rows.append({"sequence":seq,"arm":arm,"task":"decode" if task=="decode" else "world",
                     "role":"latent-label-agreement" if task=="latent" else "semantic-strict",
                     "wire":wire,"wire_sha256":sha(raw),"wire_bytes":len(raw),
                     "surface_bytes":sum(len(v.encode()) for v in texts),
                     "rule_bytes":len(rules.encode())})
    require(len(rows)==180 and sum(r["role"]=="semantic-strict" for r in rows)==144)
    require(sum(r["wire"]["max_tokens"] for r in rows)==5760)
    raw=pub.encoded({"schema":SCHEMA,"role":"GOLD-FREE-EXECUTION-CANDIDATE",
                     "authorized":False,"context_validation":"PENDING","requests":rows})
    require(len(raw)<=CAP)
    return raw


def _oracle(s,raw):
    v=exact_json(raw,8192)
    require(type(v) is dict and set(v)=={"attributes","truth"})
    attrs,t=v["attributes"],v["truth"]
    require(type(attrs) is list and len(attrs)==16 and all(type(row) is list and len(row)==4
            and all(type(x) is int and x in (0,1) for x in row) for row in attrs)
            and attrs==[list(x) for x in MEANINGS])
    require(type(t) is list and len(t)==2 and all(type(row) is list and len(row)==16
            and all(type(x) is bool for x in row) for row in t))
    # A second algorithm from the frozen recursive quantifier evaluator.
    scope=runner.old.matched.scope
    for b,w in enumerate(s["worlds"]):
        for i,(p,d,_,_) in enumerate(MEANINGS):
            require(t[b][i]==abstract.truth(w,MEANINGS[i])
                    ==scope.evaluate(scope.ast(*axes(i)),w[2*p+d]))
    return v


def grading(sample_raw,oracle_raw,execution_raw,execution_pin):
    """Separate scorer-side input; require exact wire identity and oracle agreement.

    The caller must independently obtain and timestamp the commitments before
    execution. This function cannot authenticate their author or time.
    """
    require(type(execution_raw) is bytes and len(execution_raw)<=CAP
            and sha(execution_raw)==execution_pin and execution_raw==execution(sample_raw))
    s=sample(sample_raw); v=_oracle(s,oracle_raw)
    e=exact_json(execution_raw)
    rows=[]
    conditions=_conditions()
    indexes={c:i for i,c in enumerate(conditions)}
    for seq,(arm,task,b,m,o) in enumerate(conditions):
        indices=_indices(s,task,b,o)
        if task=="decode":
            gold="".join("AB"[x^m] for i in indices for x in v["attributes"][i])
        else:
            gold="".join(("FT" if not m else "TF")[int(v["truth"][b][i])] for i in indices)
        rows.append({"sequence":seq,"wire_sha256":e["requests"][seq]["wire_sha256"],
                     "block":b,"mapping":m,"order":o,"indices":indices,"gold":gold,
                     "matched_sequence":indexes[(arm,"world",b,m,o)] if task=="latent" else None})
    for seq,row in enumerate(rows):
        arm,task,b,m,o=conditions[seq]
        other=rows[indexes[(arm,task,1-b,m,o)]]
        require(len(row["gold"])==len(other["gold"])==16
                and all(a!=b for a,b in zip(row["gold"],other["gold"])))
        if task=="latent":
            match=rows[row["matched_sequence"]]
            require(match["gold"]==row["gold"] and e["requests"][seq]["wire"]==
                    e["requests"][indexes[(arm,task,1-b,m,o)]]["wire"])
    return pub.encoded({"schema":SCHEMA,"role":"SCORER-ONLY-CANDIDATE",
                        "execution_sha256":execution_pin,"rows":rows})


def seal_transcript(execution_raw,execution_pin,attempts):
    """Executor-side byte packet, produced without the sample or scoring key."""
    require(type(execution_raw) is bytes and sha(execution_raw)==execution_pin)
    e=exact_json(execution_raw)
    require(e["schema"]==SCHEMA and e["role"]=="GOLD-FREE-EXECUTION-CANDIDATE"
            and e["authorized"] is False and len(e["requests"])==180)
    require(type(attempts) is list and len(attempts)<=180)
    rows=[]
    for i,a in enumerate(attempts):
        require(type(a) is dict and set(a)=={"sequence","wire_sha256","state","http_status","failure","response"}
                and type(a["sequence"]) is int and a["sequence"]==i
                and a["wire_sha256"]==e["requests"][i]["wire_sha256"])
        raw=a["response"]
        require(raw is None or type(raw) is bytes and len(raw)<=65536)
        require(a["state"]=="OBSERVED" or a["state"]=="FAILED" and i==len(attempts)-1)
        rows.append({**a,"response":raw.hex() if raw is not None else None})
    raw=pub.encoded({"schema":SCHEMA,"execution_sha256":execution_pin,"attempts":rows})
    require(len(raw)<=CAP)
    return raw


def score(sample_raw,oracle_raw,execution_raw,execution_pin,grading_raw,grading_pin,
          transcript_raw,transcript_pin):
    """Score a bounded offline transcript. Never grant actual-observation credit.

    Expected packet pins must come from external preregistration in a future
    experiment; this candidate does not implement external provenance.
    """
    require(type(grading_raw) is bytes and len(grading_raw)<=CAP and sha(grading_raw)==grading_pin
            and grading_raw==grading(sample_raw,oracle_raw,execution_raw,execution_pin))
    require(type(transcript_raw) is bytes and len(transcript_raw)<=CAP
            and sha(transcript_raw)==transcript_pin)
    t=exact_json(transcript_raw)
    require(type(t) is dict and set(t)=={"schema","execution_sha256","attempts"}
            and t["schema"]==SCHEMA and t["execution_sha256"]==execution_pin
            and type(t["attempts"]) is list and len(t["attempts"])<=180)
    attempts=[]
    for a in t["attempts"]:
        require(type(a) is dict and "response" in a)
        response=a["response"]
        require(response is None or type(response) is str and len(response)<=131072)
        attempts.append({**a,"response":None if response is None else bytes.fromhex(response)})
    require(seal_transcript(execution_raw,execution_pin,attempts)==transcript_raw)
    e=exact_json(execution_raw)["requests"]; key=exact_json(grading_raw)["rows"]
    require(type(attempts) is list and len(attempts)<=len(e))
    outcomes=Counter(); result=[]
    for i,(r,k) in enumerate(zip(e,key)):
        state="NOT-ATTEMPTED"; correct=None; decisions=None; usage=None
        if i<len(attempts):
            a=attempts[i]
            require(type(a) is dict and set(a)=={"sequence","wire_sha256","state","http_status","failure","response"}
                    and type(a["sequence"]) is int and a["sequence"]==i and a["wire_sha256"]==r["wire_sha256"])
            raw=a["response"]; status=a["http_status"]; failure=a["failure"]
            require(raw is None or type(raw) is bytes and len(raw)<=65536)
            req={**r,"gold":k["gold"]}
            if a["state"]=="OBSERVED":
                require(type(status) is int and status==200 and failure is None and raw is not None)
                scored=runner.score_response(raw,req)
                correct=sum(scored["correct"]); decisions=scored["correct"]
                usage=scored["server_reported_usage"]
                state="OBSERVED-VALID" if scored["format_valid"] else "OBSERVED-FORMAT-INVALID"
            else:
                require(a["state"]=="FAILED" and i==len(attempts)-1)
                if failure in ("TRANSPORT","DEADLINE","INTERRUPTED"):
                    require(status is None and raw is None)
                elif failure=="HTTP_STATUS":
                    require(type(status) is int and 100<=status<=599 and status!=200 and raw is not None)
                elif failure=="ENVELOPE":
                    require(type(status) is int and status==200 and raw is not None)
                    try: runner.score_response(raw,req)
                    except (ValueError,KeyError,TypeError,UnicodeError): pass
                    else: raise ValueError("valid response misclassified")
                else: raise ValueError("unregistered failure category")
                state="FAILED-"+failure
        outcomes[state]+=1
        result.append({"arm":r["arm"],"role":r["role"],"task":r["task"],"outcome":state,
                       "correct":correct,"decision_correct":decisions,"usage":usage,
                       "wire_bytes":r["wire_bytes"],"surface_bytes":r["surface_bytes"],
                       "block":k["block"],"indices":k["indices"],"gold":k["gold"],
                       "mapping":k["mapping"],"order":k["order"]})
    def tally(rr):
        obs=[x for x in rr if x["correct"] is not None]
        return {"correct":sum(x["correct"] for x in obs) if obs else None,
                "observed_decisions":16*len(obs),"planned_decisions":16*len(rr)}
    by_arm={}
    for arm in ARMS:
        sem=[x for x in result if x["arm"]==arm and x["role"]=="semantic-strict"]
        lat=[x for x in result if x["arm"]==arm and x["role"]=="latent-label-agreement"]
        dec=[x for x in sem if x["task"]=="decode"]
        world=[x for x in sem if x["task"]=="world"]
        ax={}
        for j,name in enumerate(AXES):
            ds=[x for x in dec if x["decision_correct"] is not None]
            # Separate decode attributes and world minimal-pair both-correct counts.
            pairs=[]; strata={True:{"planned":0,"observed":0,"both":0,"valid":0,"relation":0},
                             False:{"planned":0,"observed":0,"both":0,"valid":0,"relation":0}}
            for x in world:
                g=dict(zip(x["indices"],x["gold"]))
                d=dict(zip(x["indices"],x["decision_correct"])) if x["decision_correct"] is not None else None
                for i in range(16):
                    bit=8>>j
                    if i&bit: continue
                    s=strata[g[i]!=g[i^bit]]
                    s["planned"]+=1
                    if d is None: continue
                    both=d[i] and d[i^bit]
                    s["observed"]+=1; s["both"]+=both; pairs.append(both)
                    if x["outcome"]=="OBSERVED-VALID":
                        s["valid"]+=1; s["relation"]+=d[i]==d[i^bit]
            for s in strata.values():
                if not s["observed"]: s["both"]=None
                if not s["valid"]: s["relation"]=None
            ax[name]={"decode_correct":sum(sum(x["decision_correct"][j::4]) for x in ds) if ds else None,
                      "decode_observed":4*len(ds),"decode_planned":4*len(dec),
                      "world_both_correct":sum(pairs) if pairs else None,
                      "world_pair_observed":len(pairs),"world_pair_planned":8*len(world),
                      "world_flip":strata[True],"world_nonflip":strata[False]}
        complete=all(x["correct"] is not None for x in sem)
        by_arm[arm]={"semantic":tally(sem),"latent":tally(lat),"axes":ax,
                     "synthetic_fidelity_qualified":all(x["outcome"]=="OBSERVED-VALID" and x["correct"]==16
                                                        for x in sem) if complete else None,
                     "planned_wire_bytes":sum(x["wire_bytes"] for x in sem),
                     "planned_surface_bytes":sum(x["surface_bytes"] for x in sem),
                     "synthetic_reported_tokens":sum(x["usage"]["total_tokens"] for x in sem)
                         if complete and all(x["usage"] is not None for x in sem) else None}
    # Only diagnostic hypothetical frontier, never a scientific result.
    complete=all(x["synthetic_reported_tokens"] is not None for x in by_arm.values())
    pool=[a for a,x in by_arm.items() if x["synthetic_fidelity_qualified"]]
    def vector(a):
        x=by_arm[a]
        return tuple(x[k] for k in ("planned_surface_bytes","planned_wire_bytes","synthetic_reported_tokens"))
    front=[a for a in pool if not any(all(x<=y for x,y in zip(vector(b),vector(a)))
           and vector(b)!=vector(a) for b in pool)] if complete else None
    return {"evidence_role":"OFFLINE-CANDIDATE-DIAGNOSTIC","scientific_admission":"BLOCKED",
            "execution_sha256":execution_pin,"grading_sha256":grading_pin,"transcript_sha256":transcript_pin,
            "outcomes":dict(outcomes),"semantic":tally([x for x in result if x["role"]=="semantic-strict"]),
            "latent":tally([x for x in result if x["role"]=="latent-label-agreement"]),
            "by_arm":by_arm,"synthetic_fidelity_front":front,
            "actual_model_measurements":0,"actual_observed_cost":None,
            "frontier_status":"INCOMPLETE","descriptive_front":None,"fidelity_constrained_front":None,
            "independent_sample_verified":False,"independent_replication_verified":False}


def public_fixture():
    """Explicit public example, never a hidden or independent sample."""
    s={"schema":SCHEMA,"worlds":[[15,0,0,15],[6,9,9,6]],
       "decode_groups":[[0,7,11,12],[15,8,4,3]],
       "world_orders":[[5,2,11,7,0,13,4,8,15,3,6,12,10,1,14,9],
                       [1,2,5,6,9,0,3,4,7,8,11,10,12,15,13,14]]}
    scope=runner.old.matched.scope
    truth=[[scope.evaluate(scope.ast(*axes(i)),w[2*m[0]+m[1]]) for i,m in enumerate(MEANINGS)]
           for w in s["worlds"]]
    return pub.encoded(s),pub.encoded({"attributes":[list(m) for m in MEANINGS],"truth":truth})


def surface_axes(arm,text):
    """Finite registered fragment recognizers; no general-language claim."""
    matched=runner.old.matched
    if arm=="ast":
        return matched.scope.axes(pub.strict_json(text.encode()))
    if arm in ("en","ja","mini"):
        return matched.scope.axes(matched.scope.decode(arm,text))
    if arm=="tavi":
        act,*a=matched.tavi.decode(text)
        require(act=="assert")
        return tuple(a)
    if arm.startswith("scope-"):
        act,*a=matched.code.decode(arm,text)
        require(act=="assert")
        return tuple(a)
    require(arm=="lojban")
    # Separate strict recognizer of the registered prenex fragment, not
    # evidence for general Lojban or the pinned external parser runtime.
    words=text.split(" ")
    neg=words[:2]==["na","ku"]
    if neg: words=words[2:]
    require(len(words)==18)
    bindings={}; order=[]
    for i in (0,7):
        q,var,poi,kea,cmima,domain,kuo=words[i:i+7]
        require([poi,kea,cmima,kuo]==["poi","ke'a","cmima","ku'o"]
                and var in ("da","de","di") and var not in bindings)
        require((q,domain) in (("ro","ko'a"),("su'o","ko'e")))
        canon="x" if q=="ro" else "y"
        require(canon not in order)
        bindings[var]=canon; order.append(canon)
    end,a,p,b=words[14:]
    require(end=="zo'u" and a in bindings and b in bindings and a!=b
            and p in ("viska","sidju"))
    return ("see" if p=="viska" else "help",bindings[a]+bindings[b],"".join(order),neg)


def _visible_world(table):
    lines=table.splitlines()
    require(len(lines)==11 and lines[2]=="agent target sees helps")
    relations={}
    for line in lines[3:]:
        u,v,see,help_=line.split(" ")
        require(u in ("A0","A1","B0","B1") and v in ("A0","A1","B0","B1")
                and u[0]!=v[0] and see in ("0","1") and help_ in ("0","1"))
        for p,value in (("see",see),("help",help_)):
            require((p,u,v) not in relations)
            relations[p,u,v]=value=="1"
    require(len(relations)==16)
    return relations


def _visible_truth(a,relations):
    p,d,s,n=a
    # Explicit object relations, independent of the bitmask row selection
    # used by the scorer-side oracle. Direction follows actual parsed binders.
    def atom(x,y):
        env={"x":x,"y":y}
        return relations[p,env[d[0]],env[d[1]]]
    if s=="xy":
        value=all(any(atom(x,y) for y in ("B0","B1")) for x in ("A0","A1"))
    else:
        value=any(all(atom(x,y) for x in ("A0","A1")) for y in ("B0","B1"))
    return value!=n


def wire_oracle(request):
    """Compute a synthetic answer from visible wire only, never grading rows."""
    require(request["role"]=="semantic-strict")
    prompt=request["wire"]["messages"][0]["content"]
    def statements(lines,n):
        require(len(lines)==n)
        out=[]
        for i,line in enumerate(lines,1):
            prefix=f"{i}. "
            require(line.startswith(prefix))
            out.append(surface_axes(request["arm"],line[len(prefix):]))
        return out
    if request["task"]=="decode":
        body=prompt.split("\n\nAssertions and option labels:\n",1)[1].splitlines()
        require(len(body)==7)
        values=statements(body[:4],4)
        maps=body[4].split("; ")
        require(len(maps)==4)
        result=[]
        for a in values:
            i=next(i for i in range(16) if axes(i)==a)
            for j,(name,labels) in enumerate(zip(AXES,LABELS)):
                opt=maps[j]
                require(opt in (name+": A="+labels[0]+", B="+labels[1],
                                name+": A="+labels[1]+", B="+labels[0]))
                flipped=opt==name+": A="+labels[1]+", B="+labels[0]
                result.append("AB"[MEANINGS[i][j]^flipped])
        return "".join(result)
    table,body=prompt.split("\n\nWorld table:\n",1)[1].split("\n\nAssertions:\n",1)
    lines=body.splitlines()
    require(len(lines)==18)
    vals=statements(lines[:16],16)
    label=lines[16]
    require(label in ("Evaluate each assertion in the supplied world. Use F for false and T for true.",
                      "Evaluate each assertion in the supplied world. Use T for false and F for true."))
    labels="FT" if "F for false" in label else "TF"
    relations=_visible_world(table)
    return "".join(labels[int(_visible_truth(a,relations))] for a in vals)


def synthetic_attempts(execution_raw,grading_raw,oracle=False):
    e=exact_json(execution_raw)["requests"]; g=exact_json(grading_raw)["rows"]
    lookup={(r["arm"],r["role"],r["task"],k["mapping"],k["order"]):k["gold"]
            for r,k in zip(e,g) if k["block"]==0}
    out=[]
    for r,k in zip(e,g):
        # The synthetic semantic oracle is not allowed the withheld information.
        if oracle:
            answer=wire_oracle(r) if r["role"]=="semantic-strict" else "T"*16
        else:
            answer=lookup[(r["arm"],r["role"],r["task"],k["mapping"],k["order"])]
        out.append({"sequence":r["sequence"],"wire_sha256":r["wire_sha256"],"state":"OBSERVED",
                    "http_status":200,"failure":None,"response":gate.envelope(r,answer)})
    return out


def evaluate():
    here=Path(__file__).resolve().parent
    for n,p in (("local_information_e1_evidence_gate_observation_v16.json",V16_PIN),
                ("local_information_e1_evidence_gate_inventory_v16.json",V16_INVENTORY_PIN)):
        with (here/n).open("rb") as f: raw=f.read(128*1024+1)
        require(len(raw)<=128*1024 and sha(raw)==p)
        if n.endswith("observation_v16.json"):
            old=pub.strict_json(raw)
            require(old["status"]=="BLOCKED" and old["offline_blockers"]==list(gate.BLOCKERS))
    s,o=public_fixture(); e=execution(s); g=grading(s,o,e,sha(e))
    ta=seal_transcript(e,sha(e),synthetic_attempts(e,g))
    tb=seal_transcript(e,sha(e),synthetic_attempts(e,g,True))
    a=score(s,o,e,sha(e),g,sha(g),ta,sha(ta))
    b=score(s,o,e,sha(e),g,sha(g),tb,sha(tb))
    require(a["semantic"]["correct"]==1152 and b["semantic"]["correct"]==2304
            and a["latent"]["correct"]==b["latent"]["correct"]==288)
    r={"schema":SCHEMA,"status":"BLOCKED","candidate_status":"UNADOPTED",
       "prior_v16_sha256":V16_PIN,"prior_v16_inventory_sha256":V16_INVENTORY_PIN,
       "execution_packet_bytes":len(e),"execution_packet_sha256":sha(e),
       "grading_packet_bytes":len(g),"grading_packet_sha256":sha(g),
       "lookup_transcript_bytes":len(ta),"oracle_transcript_bytes":len(tb),
       "wire_bytes":sum(x["wire_bytes"] for x in exact_json(e)["requests"]),
       "requests":180,"max_generated_tokens":5760,"context_validation":"PENDING",
       "lookup":a,"oracle":b,"offline_blockers":list(gate.BLOCKERS),"blockers_removed":0,
       "gpu_startup_count":0,"evaluation_posts":0,"new_physical_observations":0,
       "live_transfer_authorized":False,"startup_authorized":False,"evaluation_posts_authorized":False,
       "formal_contract_changed":False,"candidate_language_changed":False,
       "independent_adoption_required":True,"external_preregistration_verified":False,
       "limitations":"Public fixture, fixed finite meanings, two worlds, no model inference. Exact complementary vectors bound only predictors ignoring world, meaning and cross-request identity. Wire oracle decodes registered fragments only; Lojban recognizer is not the external parser. No provenance, context, independent sample or actual cost certification."}
    pub.privacy_scan("prospective-bridge.json",pub.encoded(r))
    return r


if __name__=="__main__":
    try:
        require(not sys.argv[1:])
        raw=pub.encoded(evaluate())
    except (ValueError,OSError,KeyError,TypeError):
        raw=pub.encoded({"schema":SCHEMA,"status":"BLOCKED","validation_failed":True})
    sys.stdout.buffer.write(raw)
    raise SystemExit(2)
