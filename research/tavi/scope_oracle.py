"""Quantifier-scope discriminating minimal-pair world oracle (#65 / #96).

0.3.0 の独立査読指摘（w07/w01/w08/w05 で ∀A∃B と ∃B∀A が非識別になる問題）を踏まえ、
#116 の 2 個体世界（bitmask 0..255）全数に対して、量化順序（∀∃ vs ∃∀）および
方向（R(x,y) vs R(y,x)）を厳密に識別できる最小世界集合を算出・検証する。

Bit layout of world mask w in 0..255:
  bit 0: P(0),   bit 1: P(1)
  bit 2: S(0),   bit 3: S(1)
  bit 4: R(0,0), bit 5: R(0,1), bit 6: R(1,0), bit 7: R(1,1)
"""

from itertools import combinations


def rel(w, x, y):
    return bool(w & (1 << (4 + 2 * x + y)))


def formulas(w):
    """Evaluate the 4 canonical quantifier-order x direction formulas on world w."""
    return {
        "AE_xy": all(any(rel(w, x, y) for y in (0, 1)) for x in (0, 1)),
        "EA_xy": any(all(rel(w, x, y) for x in (0, 1)) for y in (0, 1)),
        "AE_yx": all(any(rel(w, y, x) for y in (0, 1)) for x in (0, 1)),
        "EA_yx": any(all(rel(w, y, x) for x in (0, 1)) for y in (0, 1)),
    }


def truth_signature(w):
    f = formulas(w)
    return (f["AE_xy"], f["EA_xy"], f["AE_yx"], f["EA_yx"])


def separating_worlds(pair):
    """Return all worlds (0..255) where formula pair (a, b) yields different truth values."""
    a, b = pair
    return tuple(w for w in range(256) if formulas(w)[a] != formulas(w)[b])


def minimum_identification_panel():
    """Two worlds suffice for the four binary formula signatures."""
    return (0b1001 << 4, 0b0011 << 4)


def anchored_redundant_panel():
    """Require the empty anchor and separation after any one missing world.

    Relation nibbles (bits 4..7, with P=S=0 for purity):
      - 0b0000 (0):   all False -> anchor (no relation holds)
      - 0b1001 (9):   R(0,0), R(1,1) -> identity / bijection (separates AE_xy!=EA_xy AND AE_yx!=EA_yx)
      - 0b0110 (6):   R(0,1), R(1,0) -> swapped bijection (separates AE_xy!=EA_xy AND AE_yx!=EA_yx)
      - 0b0011 (3):   R(0,0), R(0,1) -> x=0 relates to all, x=1 to none (AE_xy=F, EA_xy=F, AE_yx=T, EA_yx=T)
      - 0b0101 (5):   R(0,0), R(1,0) -> all relate to y=0 (AE_xy=T, EA_xy=T, AE_yx=F, EA_yx=F)
    """
    return tuple(n << 4 for n in (0b0000, 0b1001, 0b0110, 0b0011, 0b0101))


def is_fully_discriminating(worlds):
    """Return True iff every pair among the 4 canonical formulas differs on >=1 world."""
    names = ("AE_xy", "EA_xy", "AE_yx", "EA_yx")
    sigs = [formulas(w) for w in worlds]
    for a, b in combinations(names, 2):
        if all(s[a] == s[b] for s in sigs):
            return False
    return True


def non_identifiable_pairs(worlds):
    """List formula pairs that produce identical truth vectors across the given worlds."""
    names = ("AE_xy", "EA_xy", "AE_yx", "EA_yx")
    sigs = [formulas(w) for w in worlds]
    return tuple((a, b) for a, b in combinations(names, 2) if all(s[a] == s[b] for s in sigs))


def canonical_minimal_panel():
    """Legacy name for the five-world regression fixture, not the two-world minimum."""
    return anchored_redundant_panel()
