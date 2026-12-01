"""Run from this directory with python evaluate.py. Uses only the standard library."""
import hashlib
import itertools
import json
from pathlib import Path

import compact
import language


def fixed_encode(states):
    index = compact.meaning_index(states)
    return "".join(compact.ALPHABET[(index >> shift) & 15] for shift in (12, 8, 4, 0))


def fixed_decode(text):
    if len(text) != 8:
        raise ValueError("expected four CV syllables")
    index = 0
    for i in range(0, 8, 2):
        index = index * 16 + compact.ALPHABET.index(text[i:i + 2])
    return compact.from_index(index)


def truth_signature(states):
    # Bit w is truth in world w. Intersect the worlds allowed by each literal.
    signature = (1 << 256) - 1
    for feature, sign in enumerate(states):
        if sign:
            signature &= WORLD_MASKS[feature][sign > 0]
    return signature


WORLD_MASKS = [
    [sum(1 << w for w in range(256) if (w >> i) & 1 == bit) for bit in (0, 1)]
    for i in range(8)
]


def run():
    meanings = [s for s in itertools.product((0, 1, -1), repeat=8) if any(s)]
    # Independent semantic oracle, direct logical evaluation in every world.
    gold = {s: sum(1 << w for w in range(256)
                   if all(v == 0 or ((w >> i) & 1) == (v == 1) for i, v in enumerate(s)))
            for s in meanings}
    if len(set(gold.values())) != len(meanings):
        raise ValueError("domain contains equivalent meanings")
    results = {}
    for name, encode, decode in [
        ("literal", language.encode, language.decode),
        ("fixed", fixed_encode, fixed_decode),
        ("compact", compact.encode, compact.decode),
    ]:
        histogram = {}
        seen = set()
        for s in meanings:
            msg = encode(s)
            if not msg or len(msg) % 2 or any(msg[i:i+2] not in compact.ALPHABET for i in range(0, len(msg), 2)):
                raise ValueError(f"{name}: message outside the alphabet")
            recovered = decode(msg)
            if msg in seen or recovered != s or truth_signature(recovered) != gold[s]:
                raise ValueError(f"{name}: fidelity failure at {s}")
            seen.add(msg)
            n = len(msg) // 2
            histogram[n] = histogram.get(n, 0) + 1
        total = sum(n * k for n, k in histogram.items())
        results[name] = dict(histogram=histogram, total_syllables=total, max_syllables=max(histogram),
                             payload_bytes=2*total, framed_bytes=2*total+len(meanings))
    left = len(meanings)
    bound = depth = 0
    while left:
        depth += 1
        count = min(left, 16**depth)
        bound += depth * count
        left -= count
    if (results["compact"]["total_syllables"], results["compact"]["max_syllables"]) != (bound, depth):
        raise ValueError("optimality witness failed")
    root = Path(__file__).resolve().parent
    return dict(contract_sha256=hashlib.sha256((root / "contract.json").read_bytes()).hexdigest(),
                meanings=len(meanings), worlds=256, exact_cells_per_codec=len(meanings)*256,
                total_syllable_lower_bound=bound, maximum_length_lower_bound=depth, results=results,
                source_bytes={p:(root/p).stat().st_size for p in ("language.py", "compact.py", "evaluate.py")})


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2, sort_keys=True))
