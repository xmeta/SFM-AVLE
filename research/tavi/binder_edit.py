"""Fixed binder insertion locality study; not a normative language register."""
from itertools import permutations, product

NAMES = ("pu", "tu", "mu", "nu")
BINDERS = {"ba": ("A", "forall"), "bi": ("A", "exists"),
           "ca": ("B", "forall"), "ci": ("B", "exists")}
MODES = ("named", "absolute", "relative")


def encode(mode, binders, args, neg):
    if mode not in MODES:
        raise ValueError("register")
    ids = [i for i, _ in binders]
    if len(ids) not in (3, 4) or len(set(ids)) != len(ids) or set(ids) != set(range(len(ids))):
        raise ValueError("binder identities")
    if sorted(args) != [0, 1, 2] or type(neg) is not bool:
        raise ValueError("arguments")
    words = ["da"] + ["no"] * neg
    for i, binding in binders:
        words.append(next(k for k, v in BINDERS.items() if v == binding))
        if mode == "named":
            words.append(NAMES[i])
    for_marker = ids if mode == "absolute" else ids[::-1]
    return " ".join(words + ["ro"] + [
        NAMES[i if mode == "named" else for_marker.index(i)] for i in args])


def decode(mode, text):
    if mode not in MODES or type(text) is not str:
        raise ValueError("register/text")
    words = text.split(" ")
    if not all(words) or words[0] != "da" or words.count("ro") != 1:
        raise ValueError("frame")
    neg = words[1] == "no"
    start, end = 1 + neg, words.index("ro")
    prefix, refs = words[start:end], words[end+1:]
    width = 2 if mode == "named" else 1
    if len(prefix) not in (3*width, 4*width) or len(refs) != 3:
        raise ValueError("shape")
    bindings, ids = [], []
    for j in range(0, len(prefix), width):
        if prefix[j] not in BINDERS:
            raise ValueError("binder")
        bindings.append(BINDERS[prefix[j]])
        if mode == "named":
            if prefix[j+1] not in NAMES:
                raise ValueError("name")
            ids.append(NAMES.index(prefix[j+1]))
        else:
            ids.append(j)
    if set(ids) != set(range(len(ids))):
        raise ValueError("duplicate or missing name")
    args = []
    for ref in refs:
        if ref not in NAMES or NAMES.index(ref) >= len(ids):
            raise ValueError("unbound")
        i = NAMES.index(ref)
        if mode == "named":
            args.append(ids.index(i))
        elif mode == "absolute":
            args.append(i)
        else:
            args.append(len(ids)-1-i)
    if len(set(args)) != 3:
        raise ValueError("repeated reference")
    if mode == "named" and {ids[i] for i in args} != {0, 1, 2}:
        raise ValueError("incorrect named argument set")
    return tuple(bindings), tuple(args), neg


def run():
    report = {m: {"episodes": 0, "before_bytes": 0, "after_bytes": 0,
                  "insert_tokens": 0, "substitutions": 0, "by_slot": [0]*4}
              for m in MODES}
    for domains, quant, args, neg in product(
            ("AAB", "ABA", "BAA"), product(("forall", "exists"), repeat=3),
            permutations(range(3)), (False, True)):
        original = tuple(zip(domains, quant))
        before = list(enumerate(original))
        for slot, inserted in product(range(4), BINDERS.values()):
            after = before[:slot] + [(3, inserted)] + before[slot:]
            # Gold from the insertion coordinate, independent of encoder's index lookup.
            expected = tuple(i + (i >= slot) for i in args)
            for mode in MODES:
                a, b = encode(mode, before, args, neg), encode(mode, after, args, neg)
                if decode(mode, a) != (original, args, neg):
                    raise AssertionError("source mismatch")
                got = decode(mode, b)
                if got != (original[:slot] + (inserted,) + original[slot:], expected, neg):
                    raise AssertionError("edited mismatch")
                restored = tuple(i - (i > slot) for i in got[1])
                if slot in got[1] or restored != args:
                    raise AssertionError("identity projection")
                if got[0][:slot] + got[0][slot+1:] != original:
                    raise AssertionError("binder projection")
                a_words, b_words = a.split(), b.split()
                width = 2 if mode == "named" else 1
                cut = 1 + neg + width*slot
                if b_words[:cut] + b_words[cut+width:b_words.index("ro")] != a_words[:a_words.index("ro")]:
                    raise AssertionError("binder insertion alignment")
                changes = sum(x != y for x, y in zip(a_words[-3:], b_words[-3:], strict=True))
                predicted = {"named": 0, "absolute": 3-slot, "relative": slot}[mode]
                if changes != predicted:
                    raise AssertionError("reference substitution")
                row = report[mode]
                row["episodes"] += 1
                row["before_bytes"] += len(a.encode("ascii"))
                row["after_bytes"] += len(b.encode("ascii"))
                row["insert_tokens"] += width
                row["substitutions"] += changes
                row["by_slot"][slot] += changes
    for row in report.values():
        row["aligned_edits"] = row["insert_tokens"] + row["substitutions"]
    return report


if __name__ == "__main__":
    import json
    print(json.dumps(run(), indent=2))
