"""Public finite stream experiment. External, reliable repair-unit boundaries."""
from .stream_cost import CV, ORDER, RANK, N, compact, protected


def layout(k):
    if type(k) is not int or not 0 <= k < 16:
        raise ValueError("short slots")
    base = 16-k
    width = 0
    while base**2 * 16**width < N-k:
        width += 1
    return base, width


def encode(states, k):
    base, width = layout(k)
    rank = RANK[compact.meaning_index(states)]
    if rank < k:
        return CV[rank]*2
    prefix, value = divmod(rank-k, 16**width)
    a, b = divmod(prefix, base)
    suffix = "".join(CV[value // 16**i % 16] for i in reversed(range(width)))
    return protected.protect(CV[k+a] + CV[k+b] + suffix, CV)


def decode(stream, k):
    base, width = layout(k)
    if type(stream) is not str or not stream or len(stream) % 2:
        raise ValueError("invalid stream")
    pos, result = 0, []
    while pos < len(stream):
        a = CV.index(stream[pos:pos+2])
        b = CV.index(stream[pos+2:pos+4])
        if min(a, b) < k:
            if a != b:
                raise ValueError("bad short word")
            rank = a
            pos += 4
        else:
            end = pos + 2*(3+width)
            if end > len(stream):
                raise ValueError("truncated word")
            protected.verify(stream[pos:end], CV)
            rank = (a-k)*base + b-k
            for i in range(pos+4, end-2, 2):
                rank = 16*rank + CV.index(stream[i:i+2])
            rank += k
            if rank >= N:
                raise ValueError("unused word")
            pos = end
        result.append(compact.from_index(ORDER[rank]))
    return result


def replay(ranks, k, unit, faults):
    """One clean retry after rejection. Inject first-CV substitutions by word index."""
    if type(unit) is not int or unit < 1 or not ranks:
        raise ValueError("missing repair unit or words")
    if any(type(r) is not int or not 0 <= r < N for r in ranks):
        raise ValueError("rank")
    faults = set(faults)
    if any(type(i) is not int or not 0 <= i < len(ranks) for i in faults):
        raise ValueError("fault position")
    original = [compact.from_index(ORDER[r]) for r in ranks]
    payload = repair = rejected = 0
    for start in range(0, len(original), unit):
        chunk = original[start:start+unit]
        words = [encode(s, k) for s in chunk]
        clean = "".join(words)
        size = len(clean)//2
        payload += size
        for i, word in enumerate(words):
            if start+i in faults:
                words[i] = CV[(CV.index(word[:2])+1) % 16] + word[2:]
        try:
            received = decode("".join(words), k)
        except ValueError:
            rejected += 1
            repair += 1 + size
            received = decode(clean, k)
        if received != chunk:
            raise AssertionError("silent error")
    return payload, repair, rejected


def sample(n):
    """100 words: 90 occurrences shared by the first n ranks and 10 other ranks."""
    return tuple(i % n for i in range(90)) + tuple(range(20, 30))


if __name__ == "__main__":
    for n in (4, 8, 12):
        for unit in (1, 10, 100):
            rows = []
            for k in range(16):
                payload, repair, rejected = replay(sample(n), k, unit, [99])
                rows.append((payload + repair, k, payload, repair))
            print(n, unit, min(rows), rows[8])
