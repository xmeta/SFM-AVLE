"""Proposed scope register phoneme mapping and single-substitution census.

Formal phoneme tokens only: no acoustic recordings or human/AI performance.
"""
from hashlib import sha1, sha256
from itertools import combinations, product
from pathlib import Path
import json

from . import scope_code as parent

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATH = HERE / "scope_phoneme_contract.json"
BLOB = "914a33d855032cc0f3d2f12bc46d0f40b4b70992"
C = tuple("ktpmnsɾf")
V = ("a", "i")
ALPHABET = C + V
REGISTERS = ("scope-2", "scope-3", "scope-4")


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
    require(Path(parent.__file__).resolve() == (HERE / "scope_code.py").resolve(), "parent module")
    p = c["population"]
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-SCOPE-PHONEME/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-PHONOLOGY", "NONE"), "identity")
    require(tuple(p["registers"]) == REGISTERS and tuple(p["consonants"]) == C and
            tuple(p["vowels"]) == V and tuple(c+v for c in "ktpmnsrf" for v in V) == parent.ALPHABET,
            "alphabet")
    require(c["execution"]["status"] == "NOT-RUN" and
            c["execution"]["approved_audio_trials"] == 0, "execution boundary")
    return c, sha256(raw).hexdigest()


def length(register):
    require(register in REGISTERS, "register")
    return {"scope-2":2,"scope-3":3,"scope-4":4}[register]


def legal_cv(tokens):
    return all(t in (C if i%2 == 0 else V) for i,t in enumerate(tokens))


def text_to_phi(register, text):
    require(type(text) is str and len(text) == 2*length(register), "text length")
    require(all(ch in "ktpmnsrfai" for ch in text), "text alphabet")
    phi = tuple("ɾ" if ch=="r" else ch for ch in text)
    require(legal_cv(phi), "CV roles")
    # Conversion applies to clean registered codewords, not corrected text.
    meaning = parent.decode(register,text)
    require(parent.encode(register,*meaning) == text, "noncanonical text")
    return phi


def strict_decode(register, phi):
    require(len(phi) == 2*length(register) and legal_cv(phi), "phoneme CV roles")
    return parent.decode(register, "".join("r" if t=="ɾ" else t for t in phi))


def distance(a,b):
    require(len(a)==len(b), "distance length")
    return sum(x!=y for x,y in zip(a,b,strict=True))


def meanings():
    return tuple(product(("assert","ask"),("see","help"),("xy","yx"),("xy","yx"),(False,True)))


def codebook(register):
    return {text_to_phi(register,parent.encode(register,*m)):m for m in meanings()}


def phoneme_decode(register, phi, book=None):
    require(type(phi) in (tuple,list) and len(phi)==2*length(register) and
            all(t in ALPHABET for t in phi), "phoneme input")
    book = codebook(register) if book is None else book
    radius = 1 if register=="scope-4" else 0
    matches = [m for w,m in book.items() if distance(w,phi)<=radius]
    require(len(matches)==1, "unrecognized or ambiguous phonemes")
    return matches[0]


def phi_to_text(register, phi):
    meaning = phoneme_decode(register,phi)
    text = parent.encode(register,*meaning)
    require(text_to_phi(register,text)==tuple(phi), "noncanonical phonology")
    return text


def independent_book(register):
    # Separate direct formula and explicit IPA table; no parent encoder/decoder.
    alphabet = (("k","a"),("k","i"),("t","a"),("t","i"),("p","a"),("p","i"),
                ("m","a"),("m","i"),("n","a"),("n","i"),("s","a"),("s","i"),
                ("ɾ","a"),("ɾ","i"),("f","a"),("f","i"))
    result = {}
    for x in range(16):
        for y in range(2):
            digits = (x,y,x^y,x^(2*y))[:length(register)]
            phi = tuple(t for d in digits for t in alphabet[d])
            result[phi] = ("ask" if y else "assert","help" if x&8 else "see",
                           "yx" if x&4 else "xy","yx" if x&2 else "xy",bool(x&1))
    require(len(result)==32,"independent census")
    return result


def attempt(fn):
    try:
        return fn()
    except ValueError:
        return None


def label(got,want):
    return "rejected" if got is None else "correct" if got==want else "wrong"


def run():
    c,digest = contract()
    require(len(meanings())==c["population"]["meanings"]==32, "meaning count")
    reports, stimuli, gold = {}, [], {}
    for register in REGISTERS:
        book = codebook(register)
        reference = independent_book(register)
        require(book==reference,"phoneme codebook")
        n = length(register)
        row = {"phonemes":sum(map(len,book)),
               "minimum_distance":min(distance(a,b) for a,b in combinations(book,2)),
               "events":0,"legal_cv_events":0,
               "strict":dict.fromkeys(("correct","wrong","rejected"),0),
               "phoneme":dict.fromkeys(("correct","wrong","rejected"),0)}
        for phi,m in reference.items():
            text = parent.encode(register,*m)
            require(text_to_phi(register,text)==phi and phi_to_text(register,phi)==text,
                    "clean bidirectional conversion")
            require(strict_decode(register,phi)==phoneme_decode(register,phi,book)==m,
                    "clean semantic recovery")
            sid = "stim-" + str(len(stimuli)+1).zfill(3)
            stimuli.append({"id":sid,"register":register,"text":text,"phi":list(phi)})
            gold[sid] = list(m)
            for pos,old in enumerate(phi):
                for replacement in ALPHABET:
                    if replacement==old:
                        continue
                    received = phi[:pos]+(replacement,)+phi[pos+1:]
                    legal = legal_cv(received)
                    row["events"]+=1
                    row["legal_cv_events"]+=int(legal)
                    actual = attempt(lambda:strict_decode(register,received))
                    restored = attempt(lambda:phoneme_decode(register,received,book))
                    # Independent search: for legal CV strings a one-phoneme
                    # substitution is also one CV-symbol substitution.
                    radius = 1 if n==4 else 0
                    expected = [v for w,v in reference.items()
                                if sum(a!=b for a,b in zip(w,received,strict=True))<=radius]
                    target = expected[0] if len(expected)==1 else None
                    require(restored==target and actual==(target if legal else None),
                            "substitution outcome")
                    row["strict"][label(actual,m)]+=1
                    row["phoneme"][label(restored,m)]+=1
        require(row==c["expected"][register], "registered results: "+register)
        require(row["events"]==32*2*n*9 and
                all(sum(row[k].values())==row["events"] for k in ("strict","phoneme")),
                "denominators")
        reports[register]=row
    require(len(stimuli)==len(gold)==96, "stimulus census")
    return {"protocol":c["protocol"],"contract_blob":BLOB,"contract_sha256":digest,
            "evidence_role":c["role"],"certification_effect":"NONE","registers":reports,
            "stimuli":stimuli,"gold_by_id":gold,"execution_status":"NOT-RUN",
            "approved_audio_trials":0,"acoustic_duration":"NOT-MEASURED",
            "human":"NOT-MEASURED","ai":"NOT-MEASURED","official_scores":"NOT-ASSESSED"}


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,sort_keys=True,indent=2))
