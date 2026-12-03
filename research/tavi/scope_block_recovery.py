"""Aligned two-phoneme block recovery, not acoustic recognition."""
from collections import Counter
from functools import lru_cache
from hashlib import sha1, sha256
from itertools import combinations, product
from pathlib import Path
from types import MappingProxyType
import json

from . import scope_phoneme as parent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = HERE / "scope_block_recovery_contract.json"
BLOB = "5b6b88210ae3c84237de78ad8282cedb883b6cbc"
A = tuple("ktpmnsɾfai")
REGISTER = "scope-4"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def contract():
    raw = PATH.read_bytes()
    require(blob(raw) == BLOB, "contract changed")
    c = json.loads(raw)
    for path, pin in c["parents"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    require(Path(parent.__file__).resolve() == (HERE / "scope_phoneme.py").resolve(), "parent module")
    parent.contract()
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-SCOPE-BLOCK-RECOVERY/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-PHONOLOGY", "NONE"), "identity")
    require(tuple(c["population"]["alphabet"]) == A == parent.ALPHABET and
            c["population"]["register"] == REGISTER, "population")
    require(c["execution"]["status"] == "NOT-RUN" and
            c["execution"]["approved_audio_trials"] == 0, "execution boundary")
    return c, sha256(raw).hexdigest()


def block_distance(a, b):
    require(len(a) == len(b) == 8, "block length")
    return sum(a[i:i+2] != b[i:i+2] for i in range(0, 8, 2))


@lru_cache(maxsize=1)
def _book():
    # No caller-supplied codebook. Immutable internal cache.
    return MappingProxyType(parent.codebook(REGISTER))


def decode(tokens):
    require(type(tokens) in (tuple,list) and len(tokens)==8 and
            all(t in A for t in tokens), "phoneme input")
    tokens = tuple(tokens)
    matches = [m for w,m in _book().items() if block_distance(w,tokens)<=1]
    require(len(matches)==1, "unrecognized or ambiguous block")
    return matches[0]


def independent_tables(book):
    """Construct disjoint reference neighborhoods without candidate distances."""
    block, phoneme, strict = {}, {}, {}
    for w,m in book.items():
        for table in (block,phoneme,strict):
            require(w not in table,"reference collision")
            table[w]=m
        for i in range(0,8,2):
            for pair in product(A,repeat=2):
                if pair==w[i:i+2]:
                    continue
                z=w[:i]+pair+w[i+2:]
                require(z not in block,"block balls overlap")
                block[z]=m
                if sum(x!=y for x,y in zip(pair,w[i:i+2],strict=True))==1:
                    require(z not in phoneme,"phoneme balls overlap")
                    phoneme[z]=m
                if pair[0] in A[:8] and pair[1] in A[8:]:
                    require(z not in strict,"CV balls overlap")
                    strict[z]=m
    require(tuple(map(len,(strict,phoneme,block)))==(1952,2336,12704),"ball sizes")
    return {"strict":strict,"phoneme":phoneme,"block":block}


def run():
    c,digest=contract()
    book=parent.independent_book(REGISTER)
    require(dict(_book())==book and len(book)==32,"clean codebook")
    distances=Counter(block_distance(a,b) for a,b in combinations(book,2))
    require(min(distances)==3,"block minimum distance")
    tables=independent_tables(book)
    reports={g:{"events":0,**{k:[0,0,0] for k in tables}}
             for g in ("single","doubleSame","doubleDifferent","block")}
    def observe(w,m,z,group):
        actual={"strict":parent.attempt(lambda:parent.strict_decode(REGISTER,z)),
                "phoneme":parent.attempt(lambda:parent.phoneme_decode(REGISTER,z,_book())),
                "block":parent.attempt(lambda:decode(z))}
        row=reports[group]
        row["events"]+=1
        for key,value in actual.items():
            require(value==tables[key].get(z),"reference disagreement: "+key)
            row[key][0 if value==m else 2 if value is None else 1]+=1
    for w,m in book.items():
        require(decode(w)==m and parent.strict_decode(REGISTER,w)==m and
                parent.phoneme_decode(REGISTER,w,_book())==m,"clean decode")
        for i in range(8):
            for a in A:
                if a==w[i]:
                    continue
                z=w[:i]+(a,)+w[i+1:]
                observe(w,m,z,"single")
                for j in range(i+1,8):
                    for b in A:
                        if b==w[j]:
                            continue
                        v=z[:j]+(b,)+z[j+1:]
                        observe(w,m,v,"doubleSame" if i//2==j//2 else "doubleDifferent")
        for i in range(0,8,2):
            for pair in product(A,repeat=2):
                if pair!=w[i:i+2]:
                    observe(w,m,w[:i]+pair+w[i+2:],"block")
    require(reports==c["expected"],"registered outcomes")
    for row in reports.values():
        require(all(sum(row[k])==row["events"] for k in tables),"denominators")
    for key in ("events",*tables):
        if key=="events":
            require(reports["block"][key]==reports["single"][key]+reports["doubleSame"][key],
                    "union census")
        else:
            require(reports["block"][key]==[a+b for a,b in zip(
                reports["single"][key],reports["doubleSame"][key],strict=True)],"union outcomes")
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "evidence_role":c["role"],"certification_effect":"NONE","execution_status":"NOT-RUN",
            "approved_audio_trials":0,"minimum_block_distance":min(distances),
            "block_distance_histogram":dict(sorted(distances.items())),
            "neighborhood_sizes":{k:len(v) for k,v in tables.items()},
            "outcome_order":c["order"],"faults":reports,"audio":"NOT-MEASURED",
            "empirical_error_probability":"NOT-MEASURED","official_scores":"NOT-ASSESSED"}


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2))
