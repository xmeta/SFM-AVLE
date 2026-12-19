"""#96 / #98 公開開発用の二世界設計診断（非規範）。

#168 の sample の最小対条件は世界をまたぐ。公開例の第一世界では
作用域を、第二世界では述語と方向を全問無視できる。世界ごとに別の
近道を使う系は、全軸を同時に扱えなくても世界判断を全問通過し得る。

各世界・各軸で、他の入力を固定した4組中、真理値が変わる組数を数える。
否定は両端を反転するだけなので非否定側だけで十分。軸を読めず他の
3属性と世界だけを使う決定関数は、変化する組ごとに最低1問を誤る。
全16問均等なら k 組で最高 (8-k)/8。順序・表層IDなどを利用できる
系への上界ではない。復号課題や実モデルの成績は推定しない。

提案は新規設計に限り、全世界・全軸で k>=2 を事前条件とすること。
作用域差のある関係が3個以上なら、そのうち少なくとも2個が述語か
方向の隣接対となり、残り1個とその隣接先の差は最大1（10と00/11）。
従って最小値3は不可能。下記で2の達成可能性と全候補数を検算する。
同じ真理パターンの具体的な世界は代表1件にまとめ、世界の順序は区別する。これは実世界の抽出確率
ではない。公開済み世界の除外、独立性、順序、予算、gold点検は別条件。
さらに述語×方向の4関係について、二世界それぞれの作用域別真理値を
連結した列が全て異なることを提案する。これなら関係を固定的に
取り違えると少なくとも一つの世界・作用域で誤る。世界に応じて
取り違えを変える場合や、他の属性も同時に変える誤りは保証外。
既存契約・採点・受入状態は変更しない。

Run: python research/lojban_tavi/world_axis_coverage.py
"""

from collections import Counter
from itertools import product
import json


def signature(mask):
    """Bits 2*x+y encode a relation after argument direction is resolved."""
    def holds(x, y):
        return bool(mask & (1 << (2*x + y)))

    domain = range(2)
    return (all(any(holds(x, y) for y in domain) for x in domain),
            any(all(holds(x, y) for x in domain) for y in domain))


def changes(world):
    # Binary index p,d,s. Each edge occupies one bit in its axis mask.
    values = tuple(v for relation in world for v in relation)
    return tuple(sum(int(values[i] != values[i | bit]) << j
                     for j, i in enumerate(i for i in range(8) if not i & bit))
                 for bit in (4, 2, 1))


def counts(edges):
    return tuple(bin(mask).count("1") for mask in edges)


def analyze():
    classes = Counter(map(signature, range(16)))
    worlds = list(product(sorted(classes), repeat=4))
    edges = list(map(changes, worlds))
    minima = [min(counts(e)) for e in edges]
    histogram = Counter()
    distinct = Counter()
    for i, left in enumerate(edges):
        for j, right in enumerate(edges):
            if i != j and all(a | b == 15 for a, b in zip(left, right)):
                minimum = min(minima[i], minima[j])
                histogram[minimum] += 1
                if minimum == 2:
                    # A swap of two identical columns is invisible in both
                    # worlds for every scope and either polarity.
                    columns = set(zip(worlds[i], worlds[j]))
                    distinct[len(columns)] += 1

    # Public fixture from local_information_prospective_bridge.public_fixture.
    fixture = ((15, 0, 0, 15), (6, 9, 9, 6))
    public = [changes(tuple(map(signature, row))) for row in fixture]
    expected = {(False, False): 7, (True, False): 2, (True, True): 7}
    if (distinct != {2: 4, 4: 8} or classes != expected or histogram != {0: 4, 1: 16, 2: 12}
            or list(map(counts, public)) != [(4, 4, 0), (0, 0, 4)]
            or any(a | b != 15 for a, b in zip(*public))):
        raise ValueError("Unexpected finite design or public control")
    return {"axes": ["predicate", "direction", "scope"],
            "public_changed_pairs_out_of_four": list(map(counts, public)),
            "ordered_signature_pairs_by_minimum": dict(sorted(histogram.items())),
            "distinct_relations_at_minimum_two": dict(sorted(distinct.items())),
            "best_minimum": max(histogram)}


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
