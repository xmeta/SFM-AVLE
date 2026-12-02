# AGENTS.md

## Scope

These instructions apply to the entire repository.

This repository contains **SFM-AVLE (Scientific Framework for Measuring Artificial, Verification, and Co-reasoning Languages)**, a research candidate standard for evaluating artificial languages, logical languages, controlled natural languages, and human–AI co-reasoning languages.

The primary artifact is the complete SFM-AVLE specification. Treat the specification as a standards document, not as ordinary prose.

## Source of truth

- The latest released `SFM-AVLE_X.Y.Z.adoc` entry file on `main`, together with the files it includes under `spec/X.Y.Z/`, is the normative source of truth.
- Older released specification files are historical records and MUST NOT be silently rewritten.
- A normative correction to an already released version SHOULD be made by creating a new version file.
- Draft work belongs on a non-`main` branch until merged through a Pull Request.
- The repository's Git history and Pull Requests are part of the rationale/audit trail.

## Language and terminology

- Japanese is the primary prose language.
- Preserve established English technical terms when they are already normative or reduce ambiguity, including terms such as `profile`, `channel`, `benchmark`, `CMR`, `Hard Gate`, `UNDEFINED`, and `N/A`.
- Use the normative keywords consistently:
  - **MUST / SHALL** = 必須
  - **SHOULD** = 推奨
  - **MAY** = 任意
- Do not weaken or strengthen normative force accidentally while editing prose.
- Mathematical symbols, identifiers, metric IDs, profile IDs, channel IDs, and state labels are API-like interfaces. Preserve them unless the change explicitly intends to revise the interface.

## Core design principles

When proposing or implementing changes, preserve these principles unless the Pull Request explicitly argues for changing them.

1. **Evaluate observable capability, not stylistic design choices.**
   Do not award points merely because a language uses a particular grammar formalism, phonotactics, morphology, small root inventory, or one-word expression.

2. **Semantic fidelity precedes efficiency.**
   Shorter communication is valuable only under an explicit fidelity constraint.

3. **Raw measurements and multidimensional profiles are primary.**
   A scalar aggregate such as CLQI is secondary and MUST NOT hide raw metrics, uncertainty, Pareto relations, gates, or profile floors.

4. **Separate formal properties, human performance, and AI performance.**
   Do not use one as an undocumented proxy for another.

5. **Do not impute missing Required metrics.**
   Missing measurements remain missing; do not invent plausible scores.

6. **Make aggregation semantics explicit.**
   Harmonic mean, geometric mean, arithmetic/macro averaging, weighting, clipping, and calibration functions require an explicit construct-validity rationale.

7. **Treat undefined mathematical cases as first-class states.**
   Every denominator-zero case, empty set, unreachable threshold, empty required-channel set, missing population cell, and invalid benchmark cell MUST have an explicit rule such as `UNDEFINED`, `N/A`, exclusion-with-reason, or score 0 where normatively justified.

8. **Prevent double counting.**
   If two metrics observe substantially the same construct or share trials, document the overlap and ensure aggregation does not silently reward the same capability twice.

9. **Claims are bounded by evaluated channels and populations.**
   Do not generalize from an unevaluated text/speech channel, speaker/listener population, model family, modality, or benchmark stratum.

10. **Cross-modal interoperability is semantic, not literal.**
    Text↔speech success is based on modality-neutral structure and/or CMR equivalence. Exact restoration of whitespace, punctuation, Unicode representation, orthographic variation, or the original literal string is not generally required unless a separate canonical-surface-preservation claim is explicitly being tested.

## Research scope and independence

- SFM-AVLE is a language-neutral evaluation standard, not a language implementation, logical compiler, or external proof infrastructure. Tavi and Lojban are evaluation candidates; neither defines the standard or its required capabilities.
- The normative specification, scoring, certification and routine evaluation must not require a particular external language or logic implementation. A candidate-specific decoder may be necessary to evaluate that candidate, but must not become a universal requirement. Optional external verification can corroborate a declared experiment; it cannot replace the independent semantic gold, control cases, or required empirical evidence.
- Keep evaluation-contract design independent of candidate optimization. Freeze task populations, gold semantics, resources, budgets and scoring before comparative measurement. Public development results are not independent confirmation; candidate changes informed by those results require new held-out evidence for generalization claims. Never alter criteria to increase a favored candidate's score.
- Prioritize construct validity, discrimination, external validity, empirical human/AI/speech evidence, and language-design improvements supported by those findings. Use the existing research issues and their acceptance criteria. A new integration, additional audit layer, or cross-repository replay requires a concrete unresolved measurement defect or a demonstrated incremental scientific benefit; stop when existing evidence suffices for the stated claim.
- Preserve historical experiments and their frozen contracts. Do not treat optional external integrations as unfinished acceptance requirements or maintain them as a separate product. Changes to another repository require separately justified scope; this repository's research tasks do not by themselves authorize continuing another project's development.
- Formal, human and AI evidence remain separate. A bounded optimum is not a globally optimal language. Missing evidence must remain unmeasured and may not be filled with simulated or external proof results.

## Cross-modal editing rules

For the Modality Interoperability Module:

- Keep **T** (canonical Text Surface), **Φ** (canonical Phonological Surface), and **A** (Acoustic Surface) distinct.
- Keep formal T↔Φ conversion separate from empirical pipelines involving human speech, TTS, ASR, or human transcription.
- Do not allow superior TTS/ASR performance to mask a formally ambiguous language mapping.
- Do not infer empirical speech performance from a perfect formal mapping.
- Preserve semantic-critical distinctions such as negation, quantifier scope, reference, quotation, modality, number, and units.
- Character edit distance, word error rate, phoneme edit distance, or literal transcription accuracy may be diagnostics, but MUST NOT replace semantic/structural equivalence as the primary cross-modal success criterion.

## Speech editing rules

- Preserve the speech channel identifiers:
  - `S-HH`
  - `S-HA`
  - `S-AH`
  - `S-AA`
  - `S-TT`
- Speaker population and listener population are separate axes where applicable.
- P1 formal and empirical evidence remain separate.
- P2 is a human-speaker articulatory construct and MUST NOT be populated with TTS quality.
- P3 core scoring targets semantic intelligibility; lexical/boundary recovery belongs to P1 and SHOULD NOT be scored again in P3.
- AI-speaker and AI-listener diagnostics must identify exact model/version/configuration where required.

## AsciiDoc section IDs

- Every section heading at level `==` or deeper MUST have an explicit AsciiDoc custom ID on the immediately preceding line using the `[#id]` form.
- Custom IDs are stable interfaces for cross-references and deep links. Do not rely on autogenerated section IDs for normative sections.
- Use lowercase ASCII IDs with hyphens. Prefer stable semantic/structural forms such as:
  - `sec-5-1-3` for numbered sections
  - `sec-11a-3-2` for alphanumeric section numbers
  - `metric-p1`, `metric-c3a`, `metric-x4` for metric headings
  - `appendix-a` for appendices
- Once a released section ID exists, do not rename or recycle it casually. Treat an ID change as a reference-interface change and document it explicitly in the Pull Request.
- Section title wording and section IDs are independent. Minor wording changes SHOULD preserve the existing custom ID.
- IDs MUST be unique across the fully assembled specification, including files brought in through `include::`.
- When adding a new section, validate that every section has exactly one primary custom ID and that no duplicate IDs exist after all includes are resolved.
- Use the primary custom ID as the target for new `xref:` references. Auxiliary inline anchors SHOULD be avoided unless an alternate URL fragment is specifically required.

## AsciiDoc typography and separators

- Do not use TeX/LaTeX-style paired quotation remnants such as two backticks followed by two apostrophes around prose.
- When typographic double quotation marks are intended in AsciiDoc prose, use Asciidoctor's curved-double-quote form: a straight double quote plus backtick before the text, and backtick plus straight double quote after the text.
- A thematic break MUST be written as exactly three apostrophes on its own line: `'''`.
- Do not use four or more apostrophes as a thematic break.
- Ordinary linguistic apostrophes inside words and faithfully reproduced punctuation in bibliographic titles are not conversion errors and MUST NOT be normalized blindly.
- When migrating markup formats, search the assembled source for leftover delimiter patterns and render with Asciidoctor before merging.

## Specification completeness

Every released AsciiDoc specification entry and its included files SHOULD be usable without requiring a reader to reconstruct normative requirements from superseded versions.

When adding or changing a metric/module, update all affected normative surfaces in the same PR, including as applicable:

- architecture / metric tables
- benchmark families
- metric definition
- profile requirements
- channel requirements
- calibration manifest
- aggregation rules
- Hard Gates / claim-integrity rules
- gaming-resistance rules
- human/AI study requirements
- uncertainty and sensitivity requirements
- reproducibility/report schema
- evaluator checklist
- references
- version/change summary

Do not add a metric in one section while leaving profile, report, checklist, or calibration semantics inconsistent.

## Mathematical review checklist

For every formula that is added or modified, check:

- domain and codomain
- units/dimensions
- denominator-zero cases
- empty-set behavior
- missing-cell behavior
- clipping/saturation behavior
- monotonic direction
- whether higher means better
- whether the aggregation function matches the stated construct
- whether a zero component intentionally annihilates a geometric product
- whether a quantity is a score, raw metric, diagnostic, Gate, ordinal evidence level, or calibration parameter
- whether uncertainty can be propagated
- whether comparison across channels/populations is legitimate

Do not silently convert ordinal evidence levels into continuous scores.

## Evidence and citations

- Do not invent empirical support, benchmark results, references, or citations.
- If a claim depends on external research, verify the source before adding it when tools are available.
- Distinguish normative design choices from empirically established facts.
- Avoid presenting calibration budgets, thresholds, or weights as natural constants unless evidence supports that interpretation.
- Preserve a source's actual scope; do not cite a paper for a stronger claim than it supports.

## Versioning

Use version changes intentionally.

- **PATCH**: corrections, closure of undefined cases, internal-consistency fixes, or clarifications that are intended not to change the construct being measured.
- **MINOR**: new compatible metrics/modules, new profiles/channels, or substantive new normative capability requirements.
- **MAJOR**: incompatible changes to core evaluation semantics, score interpretation, or certification meaning.

If there is doubt about whether a change alters previously obtained scores or certification meaning, describe that impact explicitly in the PR rather than relying on the label alone.

Released version trees are immutable by default. Prefer adding a new complete `SFM-AVLE_X.Y.Z.adoc` entry file and its included `spec/X.Y.Z/` tree over editing the previous released version.

## GitHub Flow

After repository bootstrap, `main` is the stable branch and MUST NOT be edited directly for ordinary work.

For each change:

1. Start from current `main`.
2. Create a short-lived branch:
   - `feature/<topic>` for new capability
   - `fix/<topic>` for corrections
   - `docs/<topic>` for non-normative documentation
   - `research/<topic>` for exploratory evidence that is not yet normative
3. Make focused commits with descriptive messages.
4. Open a Pull Request to `main`.
5. In the PR, explain:
   - problem / motivation
   - normative changes
   - non-normative changes
   - affected metrics/profiles/channels
   - mathematical/undefined-case impact
   - backward-compatibility / score-comparability impact
   - validation performed
6. Review the complete diff for internal consistency.
7. Merge only after the PR is coherent and the branch contains a complete self-consistent specification.
8. Delete or stop using the short-lived branch after merge.

Prefer **squash merge** for a focused specification revision unless preserving individual commits has clear audit value.

## Pull Request quality bar

A normative PR is not ready to merge if any of the following is true:

- a formula has an undefined denominator with no rule
- a Required metric can have an empty aggregation set with no rule
- a claim can exceed the evaluated channel/population scope
- the report schema cannot represent a newly introduced state
- a profile lists a metric as Required while its prerequisites can be N/A
- a metric duplicates another construct without an explicit overlap policy
- a change modifies scoring but the change summary omits score-comparability impact
- a new module is absent from the evaluator checklist or minimum report where it is Required
- the document requires a superseded version to recover missing normative text
- prose and formula disagree about whether a zero component invalidates an aggregate

## Working style for AI agents

- Read the relevant complete AsciiDoc specification entry and all included section files before editing.
- Search all references to an affected metric/ID before changing it.
- Prefer a small coherent change over broad stylistic rewriting.
- Do not reformat unrelated sections in a normative PR.
- Preserve section anchors/headings when practical because internal references may depend on them.
- When identifying a defect, state whether it is:
  - mathematical incompleteness
  - construct-validity issue
  - normative inconsistency
  - reporting/schema inconsistency
  - benchmark-design issue
  - versioning/documentation issue
- If a requested change would create a contradiction elsewhere, fix the dependent sections in the same branch rather than leaving the repository internally inconsistent.
- If evidence is insufficient to make a normative choice, keep alternatives explicit or mark the issue for research instead of fabricating certainty.

## Before declaring a revision complete

Confirm at minimum:

- version metadata is consistent
- `Supersedes` is correct
- all section references resolve conceptually
- all metric IDs are defined once and used consistently
- formulas have total/explicit edge-case semantics
- Required/Optional/N/A rules are satisfiable
- profile requirements agree with channel prerequisites
- calibration manifest contains parameters needed by scoring
- report schema can encode all normative states
- Hard Gates match advertised claims
- sensitivity analysis covers new discretionary choices
- evaluator checklist includes the new requirements
- change summary accurately describes every normative module affected
- no historical version was silently overwritten
- the PR explains score/comparability impact

