"""Evaluate the frozen compact scope code family on all meanings and faults."""
import json
from hashlib import sha1, sha256
from itertools import combinations, product
from pathlib import Path

from research.tavi import scope, scope_code as code
from sfm_avle_ref import paired_scope as gold, paired_scope_worlds as worlds

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "b138645c24c4ff5b6c8388522ee6bdd14700439d"
DOMAINS = {"A": ("A0", "A1"), "B": ("B0", "B1")}


def blob(data):
    return sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def relations(w):
    out = {}
    for (predicate, direction), mask in zip(worlds.TABLES, worlds.get_world(w).masks, strict=True):
        for i, a in enumerate(DOMAINS["A"]):
            for j, b in enumerate(DOMAINS["B"]):
                u,v = (a,b) if direction=="xy" else (b,a)
                out[predicate,u,v] = bool(mask & (1 << (2*i+j)))
    return out


def run():
    raw = (HERE/"scope_code_contract.json").read_bytes()
    require(blob(raw)==PIN,"contract changed")
    contract = json.loads(raw)
    for path, pin in contract["parents"].items():
        require(blob((ROOT/path).read_bytes())==pin,"parent changed: "+path)
    axes = contract["meanings"]
    alphabet = tuple(contract["channel"]["alphabet"])
    require(alphabet==code.ALPHABET,"alphabet changed")
    rows = []
    for item in gold.build()["items"]:
        p,d,s,n = gold.axes(item["ast"])
        for act in axes["acts"]:
            meaning = (act,p,d,s,n)
            explicit = scope.encode(*meaning,tuple(axes["canonical_variables"]))
            require(scope.decode(explicit)==meaning,"explicit structure")
            for w in worlds.WORLDS:
                require(scope.interpret(explicit,DOMAINS,relations(w))==
                        (act,worlds.evaluate(item["ast"],w)),"explicit world mismatch")
            rows.append((meaning,item["ast"],explicit))
    meanings = {m for m,_,_ in rows}
    require(meanings==set(product(axes["acts"],axes["predicates"],axes["direction"],
                                 axes["scope"],axes["negated"])) and len(rows)==axes["count"]==32,
            "meaning census")
    explicit_symbols = sum(len(t.split(" ")) for _,_,t in rows)
    explicit_bytes = sum(len(t.encode("ascii")) for _,_,t in rows)
    result = {"protocol":contract["protocol"],"contract_sha256":sha256(raw).hexdigest(),
              "evidence_role":contract["evidence_role"],"certification_effect":"NONE",
              "n_meanings":len(rows),"n_worlds":len(worlds.WORLDS),
              "explicit_tavi":{"clean_structure_matches":len(rows),
                               "clean_world_matches":len(rows)*len(worlds.WORLDS),
                               "symbols_total":explicit_symbols,"ascii_bytes_total":explicit_bytes,
                               "with_one_byte_framing":explicit_bytes+len(rows),
                               "faults":"NOT-COMPARABLE-DIFFERENT-ALPHABET"},
              "candidates":{},"learning":"NOT-MEASURED","audio":"NOT-MEASURED",
              "runtime_closure":"NOT-MEASURED",
              "source_bytes":{p:len((ROOT/p).read_bytes()) for p in (
                  "research/tavi/scope.py","research/tavi/compact.py","research/tavi/scope_code.py")}}
    for candidate in contract["candidates"]:
        reg, length, target = candidate["id"],candidate["length"],candidate["minimum_distance"]
        require(code.LENGTHS[reg]==length,"register length mismatch")
        table = {code.encode(reg,*m):(m,ast) for m,ast,_ in rows}
        require(len(table)==len(rows),"collision")
        symbols = {t:tuple(t[i:i+2] for i in range(0,len(t),2)) for t in table}
        require(all(len(t)==length for t in symbols.values()),"fixed length mismatch")
        distance = min(sum(x!=y for x,y in zip(a,b,strict=True))
                       for a,b in combinations(symbols.values(),2))
        # If M>q then puncturing d-1 coordinates requires n-d+1 >= 2.
        require(len(table)>len(alphabet) and length==target+1 and distance==target,
                "fixed-length bound or attainment mismatch")
        outcomes = dict.fromkeys(contract["fault_outcomes"],0)
        world_matches = 0
        for text,(meaning,ast) in table.items():
            decoded = code.decode(reg,text)
            require(decoded==meaning,"clean decode mismatch")
            for w in worlds.WORLDS:
                actual = scope.interpret(scope.encode(*decoded),DOMAINS,relations(w))
                require(actual==(meaning[0],worlds.evaluate(ast,w)),"decoded truth mismatch")
                world_matches+=1
            seq = symbols[text]
            for i, original in enumerate(seq):
                for replacement in alphabet:
                    if original==replacement:
                        continue
                    damaged = "".join((*seq[:i],replacement,*seq[i+1:]))
                    try:
                        recovered = code.decode(reg,damaged)
                    except ValueError:
                        key = "REJECTED"
                    else:
                        key = "EXACT-RECOVERY" if recovered==meaning else "SILENT-SEMANTIC-CHANGE"
                    outcomes[key]+=1
        require(sum(outcomes.values())==len(rows)*length*(len(alphabet)-1),"fault census")
        expected = {2:(0,448,512),3:(0,1440,0),4:(1920,0,0)}[length]
        require(tuple(outcomes[k] for k in contract["fault_outcomes"])==expected,
                "single substitution outcomes")
        total_bytes = sum(len(t.encode("ascii")) for t in table)
        result["candidates"][reg] = {
            "length":length,"minimum_distance":distance,"fixed_length_lower_bound":target+1,
            "claim":"CLASS-OPTIMAL-FIXED-LENGTH-AT-DISTANCE",
            "clean_structure_matches":len(table),"clean_world_matches":world_matches,
            "symbols_total":len(table)*length,"ascii_bytes_total":total_bytes,
            "with_one_byte_framing":total_bytes+len(table),
            "fault_count":sum(outcomes.values()),"fault_outcomes":outcomes}
    return result


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
