"""Tavi Chain 0.1. Explicit first-frame references in a single local namespace."""
from . import binding

CV = binding.CV


def _layout(frame):
    root = binding.ROOTS[binding.FORMS[frame[:4]]]
    shape = CV.index(frame[4:6])
    sizes = binding._sizes(root["arity"], shape // 4 + 1, shape % 4 + 1)
    return tuple((arg["type"], size) for arg, size in zip(root["args"], sizes))


def _split(frame):
    axes = []
    pos = 6
    for kind, size in _layout(frame):
        axes.append((kind, frame[pos:pos + 2 * size]))
        pos += 2 * size
    return axes, frame[pos:]


def _seal(frames):
    state = len(frames) - 1
    for frame in frames:
        if type(frame) is not str or not 16 <= len(frame) <= 166 or len(frame) % 2:
            raise ValueError("invalid frame length")
        key = binding.FORMS.get(frame[:4])
        if key is None:
            raise ValueError("unknown root")
        state = binding.mul2(state) ^ sorted(binding.ROOTS).index(key)
        for i in range(4, len(frame), 2):
            state = binding.mul2(state) ^ CV.index(frame[i:i+2])
    return CV[binding.mul2(state)]


def _compress(frames):
    anchor, _ = _split(frames[0])
    parts = [frames[0]]
    for frame in frames[1:]:
        axes, tail = _split(frame)
        mask = 0
        literal = []
        for i, axis in enumerate(axes):
            if i < len(anchor) and axis == anchor[i]:
                mask |= 1 << i
            else:
                literal.append(axis[1])
        parts.append(frame[:6] + CV[mask] + "".join(literal) + tail)
    return (CV[len(parts)-1] + _seal(parts), *parts)


def pack(statements):
    """Each statement contains binding.pack arguments with chain-wide typed IDs."""
    if not 2 <= len(statements) <= 16:
        raise ValueError("expected 2..16 statements")
    return _compress(tuple(binding.pack(*statement) for statement in statements))


def unpack(chain):
    """Return all resolved Bound values or reject the entire externally framed chain."""
    if type(chain) is not tuple or not 3 <= len(chain) <= 17:
        raise ValueError("invalid chain")
    header, first, *rest = chain
    if header != CV[len(rest)] + _seal(chain[1:]):
        raise ValueError("bad count or check")
    resolved = [binding.unpack(first)]
    anchor, _ = _split(first)
    frames = [first]
    for part in rest:
        layout = _layout(part)
        mask = CV.index(part[6:8])
        if mask >= 1 << len(layout):
            raise ValueError("unknown argument slot")
        pos = 8
        axes = []
        for i, (kind, size) in enumerate(layout):
            if mask & (1 << i):
                if i >= len(anchor) or anchor[i][0] != kind or len(anchor[i][1]) != 2 * size:
                    raise ValueError("incompatible reference")
                axes.append(anchor[i][1])
            else:
                axes.append(part[pos:pos + 2 * size])
                pos += 2 * size
        frame = part[:6] + "".join(axes) + part[pos:]
        resolved.append(binding.unpack(frame))
        frames.append(frame)
    if _compress(frames) != chain:
        raise ValueError("noncanonical reference")
    return tuple(resolved)


def choose(statements):
    """Select the shorter representation when shared IDs and framing are external."""
    if not 2 <= len(statements) <= 16:
        raise ValueError("expected 2..16 statements")
    plain = tuple(binding.pack(*statement) for statement in statements)
    compressed = _compress(plain)
    if sum(map(len, compressed)) < sum(map(len, plain)):
        return "chain", compressed
    return "binding", plain
