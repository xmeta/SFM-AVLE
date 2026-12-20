"""Post-hoc profile diagnostic. Does not enter the frozen two-way run."""
from collections import Counter
import json

from ..tavi import common_panel, number_split, number_tasks, numbers
from .number_compare import evaluate, group, timed


def explore():
    rows = {}
    forms = []
    for tree, members, gold in number_tasks.cases():
        text = number_split.encode(tree)
        decoded = number_split.decode(text)
        value = evaluate(decoded, members)
        if decoded != tree or value != gold or type(value) is not type(gold):
            raise AssertionError(tree)
        row = rows.setdefault(group(tree), Counter())
        row["cases"] += 1
        row["syllables"] += len(text) // 2
        row["max"] = max(row["max"], len(text) // 2)
        forms.append(text)
    return rows, forms


def ranges():
    for start, stop in ((0, 16), (16, 256), (256, 4096), (4096, 65536)):
        lengths = []
        for codec in (numbers, number_split):
            lengths.append(sum(len(codec.literal(n)) // 2 for n in range(start, stop)))
        yield start, stop, lengths


if __name__ == "__main__":
    rows, texts = explore()
    original = [common_panel.encode(t) for t, _, _ in number_tasks.cases()]
    print(json.dumps(rows))
    print(list(ranges()))
    print(timed(lambda: [common_panel.decode(s) for s in original]),
          timed(lambda: [number_split.decode(s) for s in texts]))
