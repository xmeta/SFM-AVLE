"""Echo Refer 0.2 (Compact) — 単一束縛個体に対する述語束の圧縮符号化。

Echo Refer 0.1 (`echo_refer.py`) の意味論・16音節CVアルファベット・GF(16)列末検査を
そのまま維持しつつ、未使用だった文頭音節 7 個（ma, mi, na, ni, fa, fi, ta）を用いて
直近に参照された同一束縛個体に対する {p(x), s(x), r(x,x)} の非空部分集合を 1 音節で
表現する。

- 互換性: Echo Refer 0.1 の既存フレーム（ka/ki/pa/sa/ra）もそのまま復号可能。
- 拡張符号: bit0 = p(x), bit1 = s(x), bit2 = r(x,x)（mask ∈ 1..7）。
  `ti` を直後に置く必要はなく、直近に bind または参照された個体 x（`active`）に適用する。
  明示的な `pa/sa/ra` 文の後でも `active` は更新される。
- 誤り耐性: 末尾に Echo Refer 0.1 と同一の GF(16) 検査音節を付与する。
  単一音節置換・異なる隣接音節の交換は 100% 検出する。
- 範囲外: 挿入・削除・多重誤り・任意距離交換・2個体の異なる組合せ束は対象外。
"""

from . import echo_logic as logic, echo_plain_join as join, echo_refer as base

# Unused sentence-leading CV syllables in Echo Refer 0.1:
# mask 1..7 -> non-empty subset of (p, s, r_self)
BUNDLE_SYLLABLES = ("ma", "mi", "na", "ni", "fa", "fi", "ta")
BUNDLE_TO_MASK = {syl: idx + 1 for idx, syl in enumerate(BUNDLE_SYLLABLES)}
MASK_TO_BUNDLE = {idx + 1: syl for idx, syl in enumerate(BUNDLE_SYLLABLES)}


def _mask_to_rows(mask, name):
    rows = []
    if mask & 1:
        rows.append(("p", name))
    if mask & 2:
        rows.append(("s", name))
    if mask & 4:
        rows.append(("r", name, name))
    return rows


def _is_self_pred(row, target):
    op, *args = row
    if op in ("p", "s") and len(args) == 1 and args[0] == target:
        return 1 if op == "p" else 2
    if op == "r" and len(args) == 2 and args[0] == target and args[1] == target:
        return 4
    return 0


def encode(messages):
    """Encode Echo Refer sentences using 1-syllable predicate bundles where lossless."""
    rows = tuple(tuple(row) for row in messages)
    base._validate(rows)
    parts = []
    active = None
    i = 0
    while i < len(rows):
        row = rows[i]
        op, *args = row
        if op == "bind":
            parts.append(base.BIND[base.NAMES.index(args[0])] + join._header(args[1]))
            active = args[0]
            i += 1
            continue
        # Try bundling maximal consecutive unique self-predicates on the active referent.
        if active is not None:
            bit = _is_self_pred(row, active)
            if bit:
                mask = bit
                j = i + 1
                while j < len(rows):
                    nxt_bit = _is_self_pred(rows[j], active)
                    if nxt_bit == 0 or (mask & nxt_bit):
                        break
                    mask |= nxt_bit
                    j += 1
                # Emit bundle if it saves syllables (always true for >=1 predicates:
                # 1 syl vs 2-3 syl in Echo Refer 0.1).
                parts.append(MASK_TO_BUNDLE[mask])
                i = j
                continue
        parts.append(base.PRED[op] + "".join(args))
        if op in ("p", "s"):
            active = args[0]
        i += 1
    body = "".join(parts)
    return body + logic.ALPHABET[logic.mul2(logic._residue(body))]


def decode(text):
    """Decode both Echo Refer 0.1 frames and 0.2 bundled frames into canonical rows."""
    if not isinstance(text, str) or len(text) < 4 or len(text) % 2 or logic._residue(text):
        raise ValueError("invalid frame")
    body, pos, rows = text[:-2], 0, []
    active = None
    while pos < len(body):
        cv = body[pos:pos+2]
        pos += 2
        if cv in base.BIND:
            expr, pos = join.read_expression(body, pos)
            name = base.NAMES[base.BIND.index(cv)]
            rows.append(("bind", name, expr))
            active = name
        elif cv in BUNDLE_TO_MASK:
            if active is None:
                raise base.BindingError("undefined", len(rows) + 1)
            rows.extend(_mask_to_rows(BUNDLE_TO_MASK[cv], active))
        elif cv in base.REVERSE:
            op = base.REVERSE[cv]
            end = pos + (4 if op == "r" else 2)
            if end > len(body):
                raise ValueError("truncated arguments")
            args = tuple(body[i:i+2] for i in range(pos, end, 2))
            rows.append((op, *args))
            if op in ("p", "s"):
                active = args[0]
            pos = end
        else:
            raise ValueError("unknown sentence")
    base._validate(rows)
    return tuple(rows)


def interpret(text, worlds):
    """Interpret a compact or legacy frame atomically against per-sentence worlds."""
    rows = decode(text)
    canonical = base.encode(rows)
    return base.interpret(canonical, worlds)
