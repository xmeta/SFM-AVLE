"""Systematic single-substitution correction over registered F13 frames."""
from functools import lru_cache
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
import json

from research.tavi import single_symbol_check as previous
from research.tavi import defined_concept as candidate

PATH = Path(__file__).resolve().with_name("single_symbol_correction_contract.json")
ROOT = PATH.parents[2]
BLOB = "03218de15d635cd597e1842beee30725d9df98a1"
ALPHABET = ("da", "di", "nu", "no", "ba", "bi", "ke", "ko", "po", "so", "ro", "pu", "tu")
INDEX = {word: i for i, word in enumerate(ALPHABET)}
LENGTHS = (7, 9, 10, 12, 13)
FRAME_LENGTHS = {k + (3 if k == 13 else 2): k for k in LENGTHS}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def blob(raw):
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def contract():
    raw = PATH.read_bytes()
    require(blob(raw) == BLOB, "contract changed")
    c = json.loads(raw)
    for path, pin in c["parent_blobs"].items():
        require(blob((ROOT / path).read_bytes()) == pin, "parent changed: " + path)
    for module, path in ((candidate, "research/tavi/defined_concept.py"),
                         (previous, "research/tavi/single_symbol_check.py")):
        require(Path(module.__file__).resolve() == (ROOT / path).resolve(), "parent module path")
    require(tuple(c["population"]["alphabet"]) == ALPHABET == previous.ALPHABET
            and tuple(c["population"]["data_lengths"]) == LENGTHS, "registered code")
    return c, sha256(raw).hexdigest()


@lru_cache(maxsize=None)
def columns(k):
    require(k in LENGTHS, "data length")
    if k == 13:
        return tuple((1, i, 1) for i in range(k)) + ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    return tuple((1, i+1) for i in range(k)) + ((1, 0), (0, 1))


def syndrome(values, cols):
    return tuple(sum(x * col[j] for x, col in zip(values, cols)) % 13
                 for j in range(len(cols[0])))


@lru_cache(maxsize=None)
def error_table(k):
    cols = columns(k)
    table = {}
    for pos, col in enumerate(cols):
        for magnitude in range(1, 13):
            s = tuple(magnitude * x % 13 for x in col)
            require(any(s) and s not in table, "syndrome collision")
            table[s] = (pos, magnitude)
    require(len(table) == len(cols)*12, "syndrome census")
    return table


def encode(words):
    cols = columns(len(words))
    require(all(w in INDEX for w in words), "data alphabet")
    values = [INDEX[w] for w in words]
    checks = syndrome(values, cols)
    return tuple(words) + tuple(ALPHABET[-x % 13] for x in checks)


def decode(frame):
    """Only known-length frames and zero/one substitution are guaranteed."""
    require(len(frame) in FRAME_LENGTHS and all(w in INDEX for w in frame), "frame")
    k = FRAME_LENGTHS[len(frame)]
    cols = columns(k)
    values = [INDEX[w] for w in frame]
    s = syndrome(values, cols)
    changed = any(s)
    if changed:
        error = error_table(k).get(s)
        require(error is not None, "unrecognized syndrome")
        pos, magnitude = error
        values[pos] = (values[pos] - magnitude) % 13
        require(not any(syndrome(values, cols)), "correction failed")
    return tuple(ALPHABET[x] for x in values[:k]), changed


def receive(frames, reuse):
    """Decode transport first, then process actual parent candidate session."""
    session = candidate.Session()
    corrected = 0
    outcomes = []
    for i, frame in enumerate(frames):
        try:
            words, changed = decode(frame)
            corrected += int(changed)
            text = " ".join(words)
            if reuse and i == 0:
                session.install(text)
            else:
                outcomes.append(session.request(text, "reuse" if reuse else "inline"))
        except ValueError:
            if not (reuse and i == 0):
                outcomes.append(None)
    return tuple(outcomes), corrected


def run():
    c, digest = contract()
    p = c["population"]
    require((c["protocol"], c["role"], c["certification_effect"]) ==
            ("TAVI-SINGLE-SYMBOL-CORRECTION/0.1.0", "PUBLIC-DEVELOPMENT-FORMAL-TEXT", "NONE"), "identity")
    # Verify the independently specified column-multiple census at every length.
    census = {}
    for k in LENGTHS:
        cols = columns(k)
        reference = ([(1, i, 1) for i in range(13)] + [(1,0,0), (0,1,0), (0,0,1)]
                     if k == 13 else [(1,i) for i in range(1,k+1)] + [(1,0),(0,1)])
        require(list(cols) == reference, "registered columns")
        values = {tuple(a*x % 13 for x in col) for col in reference for a in range(1,13)}
        require(len(values) == len(reference)*12 and all(any(s) for s in values)
                and values == set(error_table(k)), "independent syndrome census")
        census[str(k)] = len(values)
    concepts = list(product(p["quantifiers"], p["connectives"], p["orientations"], p["negations"]))
    contexts = list(product(p["quantifiers"], p["connectives"]))
    require(len(concepts) == len(set(concepts)) == p["concepts"]
            and len(contexts) == len(set(contexts)) == p["contexts"], "population")
    asts = {(d,t): previous.ast(d,t) for d in concepts for t in contexts}
    require(len(set(asts.values())) == 128, "AST census")
    vectors = {}
    for (d,t), node in asts.items():
        expected = sum(1 << w for w in range(p["worlds"]) if previous.gold(d,t,w))
        actual = sum(1 << w for w in range(p["worlds"]) if candidate.evaluate(node,w))
        require(actual == expected, "candidate truth")
        vectors[node] = expected

    reports = {}
    for reuse in (False, True):
        mode = "reuse" if reuse else "inline"
        row = dict.fromkeys(("messages", "tokens", "ascii_bytes", "events", "request_slots",
                             "correct", "wrong", "rejected", "truth_mismatch_cells", "corrected_frames"), 0)
        for d in concepts:
            plain = ([previous.definition(d)] + [previous.request(t) for t in contexts] if reuse
                     else [previous.request(t,d) for t in contexts])
            frames = [encode(w) for w in plain]
            intended = tuple(asts[d,t] for t in contexts)
            require(receive(frames,reuse) == (intended,0), "clean session")
            for frame, words in zip(frames,plain,strict=True):
                require(decode(frame) == (words,False), "clean frame")
            row["messages"] += len(frames)
            row["tokens"] += sum(map(len,frames))
            row["ascii_bytes"] += sum(len(" ".join(w).encode("ascii")) for w in frames)
            for i, frame in enumerate(frames):
                for j, old in enumerate(frame):
                    for new in ALPHABET:
                        if new == old:
                            continue
                        mutated = frame[:j] + (new,) + frame[j+1:]
                        require(decode(mutated) == (plain[i],True), "exact frame restoration")
                        outcome, count = receive(frames[:i] + [mutated] + frames[i+1:], reuse)
                        require(count == 1, "correction count")
                        row["corrected_frames"] += count
                        row["events"] += 1
                        row["request_slots"] += len(outcome)
                        for got,want in zip(outcome,intended,strict=True):
                            if got is None:
                                row["rejected"] += 1
                            elif got == want:
                                row["correct"] += 1
                            else:
                                row["wrong"] += 1
                                row["truth_mismatch_cells"] += (vectors[got] ^ vectors[want]).bit_count()
                        require(outcome == intended, "semantic restoration")
        require(row["events"] == row["tokens"]*12
                and row["request_slots"] == row["events"]*4
                and row["correct"] + row["wrong"] + row["rejected"] == row["request_slots"],
                "denominators")
        require(row == c["expected"][mode], "registered results: " + mode)
        reports[mode] = row
    return {"protocol": c["protocol"], "contract_blob": BLOB, "contract_sha256": digest,
            "parent_blobs": c["parent_blobs"], "evidence_role": c["role"],
            "certification_effect": c["certification_effect"], "candidates": reports,
            "syndrome_census": census, "verified_ast_vectors": len(vectors),
            "empirical_error_probability": "NOT-MEASURED",
            "retransmission": "NOT-MEASURED"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
