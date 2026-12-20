"""Extract discovery candidates from Princeton WordNet data files."""
import argparse
from collections import Counter
from graphlib import TopologicalSorter
from hashlib import sha256
import json
from pathlib import Path


def audit(path, pos):
    raw = path.read_bytes()
    labels = {}
    parents = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip() or line.startswith("  "):
            continue
        fields = line.partition("|")[0].split()
        key, _, kind, count = fields[:4]
        end = 4 + 2 * int(count, 16)
        if kind != pos or key in labels or not key.isdigit() or end == 4:
            raise ValueError(f"invalid or duplicate {pos}:{key}")
        labels[key] = fields[4:end:2]
        parents[key] = set()
        for index in range(end + 1, end + 1 + 4 * int(fields[end]), 4):
            relation, target, target_pos, _ = fields[index:index + 4]
            if relation in ("@", "@i"):
                if target_pos != pos:
                    raise ValueError(f"cross-POS parent of {key}")
                parents[key].add(target)
    if not labels:
        raise ValueError("empty inventory")
    depth = {}
    for key in TopologicalSorter(parents).static_order():
        if key not in labels:
            raise ValueError(f"missing parent {key}")
        depth[key] = 1 + min((depth[p] for p in parents[key]), default=-1)
    top = sorted(k for k in labels if depth[k] <= 1)
    counts = Counter(w for k in top for w in {s.casefold() for s in labels[k]})
    return {
        "sha256": sha256(raw).hexdigest(),
        "synsets": len(labels),
        "multiple_parents": sum(len(p) > 1 for p in parents.values()),
        "depth_counts": dict(sorted(Counter(depth.values()).items())),
        "shared_top_labels": sorted(w for w, n in counts.items() if n > 1),
        "candidates": [
            {"offset": k, "lemmas": labels[k], "depth": depth[k],
             "parents": sorted(parents[k])} for k in top
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dictionary", type=Path)
    directory = parser.parse_args().dictionary
    print(json.dumps({part: audit(directory / ("data." + part), part[0])
                      for part in ("noun", "verb")}, indent=2))
