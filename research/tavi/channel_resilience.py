"""Synthetic channel resilience & cost audit for Tavi Protected / Spoken (#229).

Measures exact detection vs. misacceptance rates for:
- single-syllable substitutions,
- adjacent transpositions,
- single-syllable deletions and insertions,
- compensating 2-syllable substitutions (explicitly quantifying collisions),
- explicit frame-boundary resynchronization after insertion/deletion.

Also separates plain Unified syllable cost (`semantic.seal`) from full routed
CV spelling (`spoken.spell`: session/speaker/listener/body/check).

Note: Real-speech acoustic confusion matrices across native languages, noise,
and speech rates are NOT measured here.
"""
from dataclasses import dataclass
from typing import Iterable

from . import protected, semantic, spoken


SYNC_MARKER = "|"


@dataclass(frozen=True)
class PerturbationStats:
    kind: str
    tested: int
    rejected: int
    misaccepted: int

    @property
    def misaccept_rate(self) -> float:
        return (self.misaccepted / self.tested) if self.tested else 0.0


def cost_breakdown(session: str, speaker: str, listener: str, text: str) -> dict[str, int]:
    """Separate body, routing/session, check, and spelling syllable costs."""
    sealed = semantic.seal(text)
    plain_body_syllables = len(text.replace(" ", "").replace('"', "")) // 2
    sealed_syllables = len(sealed.replace(" ", "").replace('"', "")) // 2
    plain_check_syllables = sealed_syllables - plain_body_syllables

    spelled = spoken.spell(session, speaker, listener, text)
    spelled_syllables = len(spelled) // 2
    # spoken.spell encodes UTF-8 bytes as 2 hex-CV syllables/byte + 2 check CV syllables.
    header_bytes = len("\n".join((session, speaker, listener, "")).encode("utf8"))
    body_bytes = len(text.encode("utf8"))
    return {
        "plain_body_syllables": plain_body_syllables,
        "plain_check_syllables": plain_check_syllables,
        "plain_total_syllables": sealed_syllables,
        "spoken_header_syllables": 2 * header_bytes,
        "spoken_body_syllables": 2 * body_bytes,
        "spoken_check_syllables": 2,
        "spoken_total_syllables": spelled_syllables,
        "spoken_overhead_vs_plain": spelled_syllables - sealed_syllables,
    }


def _split_cv(frame: str) -> list[str]:
    if len(frame) % 2:
        raise ValueError("expected whole CV syllables")
    return [frame[i:i + 2] for i in range(0, len(frame), 2)]


def audit_spoken_frame(
    session: str,
    speaker: str,
    listener: str,
    text: str,
    *,
    max_two_sub_pairs: int = 200,
) -> dict[str, PerturbationStats]:
    """Audit `spoken.spell` / `spoken.hear` across synthetic syllable faults."""
    frame = spoken.spell(session, speaker, listener, text)
    syls = _split_cv(frame)
    n = len(syls)
    alpha = protected.SHORT

    # 1. Single-syllable substitutions (exhaustive).
    sub_tested = sub_rej = sub_mis = 0
    for i in range(n):
        orig = syls[i]
        for alt in alpha:
            if alt == orig:
                continue
            cand = "".join(syls[:i] + [alt] + syls[i + 1:])
            sub_tested += 1
            try:
                spoken.hear(cand, session=session)
            except ValueError:
                sub_rej += 1
            else:
                sub_mis += 1

    # 2. Adjacent transpositions of distinct syllables (exhaustive).
    tr_tested = tr_rej = tr_mis = 0
    for i in range(n - 1):
        if syls[i] == syls[i + 1]:
            continue
        cand = "".join(syls[:i] + [syls[i + 1], syls[i]] + syls[i + 2:])
        tr_tested += 1
        try:
            spoken.hear(cand, session=session)
        except ValueError:
            tr_rej += 1
        else:
            tr_mis += 1

    # 3. Single-syllable deletions (exhaustive).
    del_tested = del_rej = del_mis = 0
    for i in range(n):
        cand = "".join(syls[:i] + syls[i + 1:])
        del_tested += 1
        try:
            spoken.hear(cand, session=session)
        except ValueError:
            del_rej += 1
        else:
            del_mis += 1

    # 4. Single-syllable insertions (exhaustive over alphabet at start, middle, end).
    ins_tested = ins_rej = ins_mis = 0
    for i in (0, n // 2, n):
        for alt in alpha:
            cand = "".join(syls[:i] + [alt] + syls[i:])
            ins_tested += 1
            try:
                spoken.hear(cand, session=session)
            except ValueError:
                ins_rej += 1
            else:
                ins_mis += 1

    # 5. Double-syllable substitutions (sampled positions, all (delta != 0) pairs)
    #    explicitly exposing any undetected multi-error collisions.
    d2_tested = d2_rej = d2_mis = 0
    pair_count = 0
    for i in range(n):
        for j in range(i + 1, n):
            if pair_count >= max_two_sub_pairs:
                break
            pair_count += 1
            orig_i = alpha.index(syls[i])
            orig_j = alpha.index(syls[j])
            # Pick two non-zero deltas that preserve total sum mod 16 (worst-case probe).
            for d in range(1, 16):
                alt_i = alpha[(orig_i + d) % 16]
                alt_j = alpha[(orig_j - d) % 16]
                mut = list(syls)
                mut[i] = alt_i
                mut[j] = alt_j
                cand = "".join(mut)
                d2_tested += 1
                try:
                    spoken.hear(cand, session=session)
                except ValueError:
                    d2_rej += 1
                else:
                    d2_mis += 1
        if pair_count >= max_two_sub_pairs:
            break

    return {
        "single_sub": PerturbationStats("single_sub", sub_tested, sub_rej, sub_mis),
        "adj_transpose": PerturbationStats("adj_transpose", tr_tested, tr_rej, tr_mis),
        "single_delete": PerturbationStats("single_delete", del_tested, del_rej, del_mis),
        "single_insert": PerturbationStats("single_insert", ins_tested, ins_rej, ins_mis),
        "two_sub_sum_preserving": PerturbationStats("two_sub_sum_preserving", d2_tested, d2_rej, d2_mis),
    }


def encode_stream(frames: Iterable[str]) -> str:
    """Join externally delimited spoken frames with an explicit out-of-band sync marker."""
    return SYNC_MARKER.join(frames)


def decode_stream_resync(stream: str, *, session: str) -> list[tuple[str, str, str] | None]:
    """Decode each delimited turn independently; failed turns yield `None` without losing sync."""
    results: list[tuple[str, str, str] | None] = []
    for chunk in stream.split(SYNC_MARKER):
        try:
            results.append(spoken.hear(chunk, session=session))
        except ValueError:
            results.append(None)
    return results
