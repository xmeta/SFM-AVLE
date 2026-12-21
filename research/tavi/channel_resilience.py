"""Synthetic channel resilience & cost audit for Tavi Protected / Spoken (#229).

Measures exact detection vs. misacceptance rates for:
- single-syllable substitutions (exhaustive),
- adjacent transpositions of distinct syllables (exhaustive),
- single-syllable deletions (exhaustive) and insertions (exhaustive over all n+1 positions),
- dual-checksum-preserving 2-syllable substitutions `(i - j) * d ≡ 0 (mod 16)`
  stratified by header vs. body, explicitly separating `checksum_passed` from
  final `spoken.hear` acceptance (`misaccepted`),
- explicit frame-boundary resynchronization after insertion/deletion assuming
  an intact out-of-band marker `|`.

Also separates plain Unified syllable cost (`semantic.seal` subset only) from
full routed CV spelling (`spoken.spell`: session/speaker/listener/body/check).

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
    checksum_passed: int = 0
    decoded_collisions: tuple[tuple[str, str, str], ...] = ()

    @property
    def misaccept_rate(self) -> float:
        return (self.misaccepted / self.tested) if self.tested else 0.0


def cost_breakdown(session: str, speaker: str, listener: str, text: str) -> dict[str, int]:
    """Separate body, routing/session, check, and spelling syllable costs.

    Scope: restricted to the canonical Unified subset accepted by `semantic.seal`
    (bare CV words and integer `xu` tags; excludes `name`/`loan` tags and `vo `
    group-addressed turns).
    """
    sealed = semantic.seal(text)
    plain_body_syllables = len(text.replace(" ", "").replace('"', "")) // 2
    sealed_syllables = len(sealed.replace(" ", "").replace('"', "")) // 2
    plain_check_syllables = sealed_syllables - plain_body_syllables

    spelled = spoken.spell(session, speaker, listener, text)
    spelled_syllables = len(spelled) // 2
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


def _passes_spoken_checksum(syls: list[str]) -> bool:
    alpha = protected.SHORT
    digits = [alpha.index(s) for s in syls]
    return spoken._checks(digits[:-2]) == digits[-2:]


def _probe_dual_check_pairs(
    syls: list[str],
    left_positions: range,
    right_positions: range,
    *,
    session: str,
    kind: str,
    check_equation_only: bool = True,
    max_decoded_samples: int = 3,
) -> PerturbationStats:
    """Exhaustively probe 2-syllable payload perturbations preserving BOTH mod-16 checks:
    `d_i' = (d_i + d) % 16`, `d_j' = (d_j - d) % 16` with `(i - j) * d ≡ 0 (mod 16)`.
    """
    alpha = protected.SHORT
    tested = rejected = misaccepted = checksum_passed = 0
    collisions: list[tuple[str, str, str]] = []
    left_list = list(left_positions)
    right_set = list(right_positions)
    same_range = left_list == right_set
    for idx_a, i in enumerate(left_list):
        orig_i = alpha.index(syls[i])
        targets = left_list[idx_a + 1:] if same_range else right_set
        for j in targets:
            if j <= i:
                continue
            orig_j = alpha.index(syls[j])
            for d in range(1, 16):
                if check_equation_only and ((i - j) * d) % 16 != 0:
                    continue
                if not check_equation_only:
                    mut_tmp = list(syls)
                    mut_tmp[i] = alpha[(orig_i + d) % 16]
                    mut_tmp[j] = alpha[(orig_j - d) % 16]
                    if not _passes_spoken_checksum(mut_tmp):
                        continue
                mut = list(syls)
                mut[i] = alpha[(orig_i + d) % 16]
                mut[j] = alpha[(orig_j - d) % 16]
                tested += 1
                if _passes_spoken_checksum(mut):
                    checksum_passed += 1
                cand = "".join(mut)
                try:
                    decoded = spoken.hear(cand, session=session)
                except ValueError:
                    rejected += 1
                else:
                    misaccepted += 1
                    if len(collisions) < max_decoded_samples:
                        collisions.append(decoded)
    return PerturbationStats(
        kind=kind,
        tested=tested,
        rejected=rejected,
        misaccepted=misaccepted,
        checksum_passed=checksum_passed,
        decoded_collisions=tuple(collisions),
    )


def audit_spoken_frame(
    session: str,
    speaker: str,
    listener: str,
    text: str,
) -> dict[str, PerturbationStats]:
    """Audit `spoken.spell` / `spoken.hear` across synthetic syllable faults."""
    frame = spoken.spell(session, speaker, listener, text)
    syls = _split_cv(frame)
    n = len(syls)
    alpha = protected.SHORT
    session_end = 2 * len(session.encode("utf8"))
    header_len = 2 * len("\n".join((session, speaker, listener, "")).encode("utf8"))
    payload_end = n - 2  # exclude 2 trailing check syllables

    # 1. Single-syllable substitutions (exhaustive over all n positions × 15 alternatives).
    sub_tested = sub_rej = sub_mis = sub_chk = 0
    for i in range(n):
        orig = syls[i]
        for alt in alpha:
            if alt == orig:
                continue
            mut = syls[:i] + [alt] + syls[i + 1:]
            sub_tested += 1
            if _passes_spoken_checksum(mut):
                sub_chk += 1
            try:
                spoken.hear("".join(mut), session=session)
            except ValueError:
                sub_rej += 1
            else:
                sub_mis += 1

    # 2. Adjacent transpositions of distinct syllables (exhaustive).
    tr_tested = tr_rej = tr_mis = tr_chk = 0
    for i in range(n - 1):
        if syls[i] == syls[i + 1]:
            continue
        mut = syls[:i] + [syls[i + 1], syls[i]] + syls[i + 2:]
        tr_tested += 1
        if _passes_spoken_checksum(mut):
            tr_chk += 1
        try:
            spoken.hear("".join(mut), session=session)
        except ValueError:
            tr_rej += 1
        else:
            tr_mis += 1

    # 3. Single-syllable deletions (exhaustive over all n positions).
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

    # 4. Single-syllable insertions (exhaustive over all n + 1 positions × 16 syllables).
    ins_tested = ins_rej = ins_mis = 0
    for i in range(n + 1):
        for alt in alpha:
            cand = "".join(syls[:i] + [alt] + syls[i:])
            ins_tested += 1
            try:
                spoken.hear(cand, session=session)
            except ValueError:
                ins_rej += 1
            else:
                ins_mis += 1

    # 5. Dual-checksum-preserving 2-syllable substitutions stratified by region:
    #    header (session/speaker/listener) vs. body (canonical Unified text).
    two_session = _probe_dual_check_pairs(
        syls, range(0, session_end), range(0, session_end),
        session=session, kind="two_sub_dual_check_session",
    )
    two_routing = _probe_dual_check_pairs(
        syls, range(session_end, header_len), range(session_end, header_len),
        session=session, kind="two_sub_dual_check_routing",
    )
    two_header = _probe_dual_check_pairs(
        syls, range(0, header_len), range(0, header_len),
        session=session, kind="two_sub_dual_check_header",
    )
    two_body = _probe_dual_check_pairs(
        syls, range(header_len, payload_end), range(header_len, payload_end),
        session=session, kind="two_sub_dual_check_body",
    )
    two_header_body = _probe_dual_check_pairs(
        syls, range(0, header_len), range(header_len, payload_end),
        session=session, kind="two_sub_dual_check_header_body",
    )
    two_payload_check = _probe_dual_check_pairs(
        syls, range(0, payload_end), range(payload_end, n),
        session=session, kind="two_sub_dual_check_payload_check",
        check_equation_only=False,
    )

    return {
        "single_sub": PerturbationStats("single_sub", sub_tested, sub_rej, sub_mis, sub_chk),
        "adj_transpose": PerturbationStats("adj_transpose", tr_tested, tr_rej, tr_mis, tr_chk),
        "single_delete": PerturbationStats("single_delete", del_tested, del_rej, del_mis),
        "single_insert": PerturbationStats("single_insert", ins_tested, ins_rej, ins_mis),
        "two_sub_dual_check_session": two_session,
        "two_sub_dual_check_routing": two_routing,
        "two_sub_dual_check_header": two_header,
        "two_sub_dual_check_body": two_body,
        "two_sub_dual_check_header_body": two_header_body,
        "two_sub_dual_check_payload_check": two_payload_check,
    }


def encode_stream(frames: Iterable[str]) -> str:
    """Join externally delimited spoken frames with an out-of-band sync marker."""
    return SYNC_MARKER.join(frames)


def decode_stream_resync(stream: str, *, session: str) -> list[tuple[str, str, str] | None]:
    """Decode each delimited turn independently; assumes intact `|` sync markers."""
    results: list[tuple[str, str, str] | None] = []
    for chunk in stream.split(SYNC_MARKER):
        try:
            results.append(spoken.hear(chunk, session=session))
        except ValueError:
            results.append(None)
    return results
