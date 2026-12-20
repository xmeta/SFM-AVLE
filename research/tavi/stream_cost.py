"""Synthetic PHYSICAL-8 framing, single-substitution and retry diagnostics."""
from . import compact, protected

CV = compact.ALPHABET
N = 3**8 - 1
# Synthetic prior: the last four features in isolation, either polarity.
HOT = tuple(x * 3**i - 1 for i in range(4, 8) for x in (1, 2))
ORDER = HOT + tuple(i for i in range(N) if i not in HOT)
RANK = {meaning: i for i, meaning in enumerate(ORDER)}
MODES = ("compact", "protected", "fixed", "short")


def encode(states, mode):
    index = compact.meaning_index(states)
    if mode in ("compact", "protected"):
        body = (compact if mode == "compact" else protected).encode(states)
        return CV[len(body)//2 - 1]*2 + body
    if mode == "short":
        rank = RANK[index]
        if rank < 8:
            return CV[rank]*2
        high, low = divmod(rank - 8, 256)
        prefix = CV[8 + high//8] + CV[8 + high % 8]
    elif mode == "fixed":
        high, low = divmod(index, 256)
        prefix = CV[high//16] + CV[high % 16]
    else:
        raise ValueError("unknown mode")
    return protected.protect(prefix + CV[low//16] + CV[low % 16], CV)


def decode(stream, mode):
    """Parse a complete nonempty stream; fail the whole batch on invalid data."""
    if mode not in MODES or type(stream) is not str or not stream or len(stream) % 2:
        raise ValueError("invalid stream")
    result = []
    pos = 0
    while pos < len(stream):
        a = CV.index(stream[pos:pos+2])
        b = CV.index(stream[pos+2:pos+4])
        pos += 4
        if mode in ("compact", "protected"):
            if a != b or a > (3 if mode == "compact" else 4):
                raise ValueError("length header")
            end = pos + 2*(a+1)
            if end > len(stream):
                raise ValueError("truncated")
            codec = compact if mode == "compact" else protected
            result.append(codec.decode(stream[pos:end]))
            pos = end
            continue
        if mode == "short" and min(a, b) < 8:
            if a != b:
                raise ValueError("short header")
            index = ORDER[a]
        else:
            if pos + 6 > len(stream):
                raise ValueError("truncated")
            protected.verify(stream[pos-4:pos+6], CV)
            low = 16*CV.index(stream[pos:pos+2]) + CV.index(stream[pos+2:pos+4])
            pos += 6
            index = (16*a + b)*256 + low
            if mode == "short":
                rank = 8 + ((a-8)*8 + b-8)*256 + low
                if rank >= N:
                    raise ValueError("unused code")
                index = ORDER[rank]
        result.append(compact.from_index(index))
    return result


def costs(mode, p=0.01):
    """Return conditional means for hot/cold, per-message independent retries."""
    if not 0 <= p < 1:
        raise ValueError("probability")
    totals = [[0, 0, 0], [0, 0, 0]]
    for i in range(N):
        states = compact.from_index(i)
        word = encode(states, mode)
        if decode(word, mode) != [states]:
            raise AssertionError("round trip")
        length = len(word)//2
        silent = 0
        for j in range(0, len(word), 2):
            for cv in CV:
                if word[j:j+2] == cv:
                    continue
                try:
                    changed = decode(word[:j] + cv + word[j+2:], mode)
                except ValueError:
                    continue
                if changed != [states]:
                    silent += 1
                else:
                    raise AssertionError("noncanonical alias")
        wrong = p * silent / (15*length)
        retry = p - wrong
        row = totals[int(i not in HOT)]
        row[0] += length
        row[1] += (length + retry)/(1 - retry)
        row[2] += wrong/(1 - retry)
    return [tuple(x/n for x in row) for row, n in zip(totals, (len(HOT), N-len(HOT)))]


if __name__ == "__main__":
    for mode in MODES:
        hot, cold = costs(mode)
        for mass in (len(HOT)/N, 0.9):
            print(mode, round(mass, 6),
                  *(round(mass*h+(1-mass)*c, 7) for h, c in zip(hot, cold)))
