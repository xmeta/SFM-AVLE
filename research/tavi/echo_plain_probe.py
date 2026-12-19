"""#97 公開診断。検査音節は費用に含め、文字位置の推定からは除く。
訓練例で属性値が文字から一意に決まる最初の位置を固定する。
位置なし・未知文字は未復元。これは単一文字からの読取可能性に限定した
形式試験。別の規則による復元、人間の学習、音声性能は測らない。
"""

from itertools import product

from . import echo_lexicon as lex, echo_logic, echo_plain


def probe(encode):
    train, test = [], []
    for c, ctx in product(lex.CONCEPTS, lex.CONTEXTS):
        q, op, direction, neg, outer, link = c + ctx
        parity = (int(q == "any") + int(op == "or") + int(direction == "yx")
                  + ("none", "whole", "p", "r").index(neg)
                  + int(outer == "any") + int(link == "or")) % 2
        word = encode([(c, ctx)])[:-2]
        (train, test)[parity].append((word, c + ctx))
    rules = []
    for axis in range(6):
        for pos in range(6):
            table = {word[pos]: meaning[axis] for word, meaning in train}
            if all(table[w[pos]] == m[axis] for w, m in train):
                rules.append((pos, table))
                break
        else:
            rules.append((None, {}))
    hits = [tuple(pos is not None and table.get(word[pos]) == meaning[j]
                  for j, (pos, table) in enumerate(rules)) for word, meaning in test]
    return (len(train), len(test), tuple(p for p, _ in rules),
            tuple(map(sum, zip(*hits))), sum(map(all, hits)))


def costs(encode):
    total = 0
    for c in lex.CONCEPTS:
        for n in range(1, 13):
            rows = [(c, lex.CONTEXTS[i % 4]) for i in range(n)]
            total += len(encode(rows)) // 2
    alternating = [(lex.CONCEPTS[i % 2], lex.CONTEXTS[0]) for i in range(24)]
    return total, len(encode(alternating)) // 2


if __name__ == "__main__":
    for encoder in (echo_logic.encode_requests, echo_plain.encode):
        print(encoder.__module__, costs(encoder), probe(encoder))
