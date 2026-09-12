# SFM-AVLE

Scientific Framework for Measuring Artificial, Verification, and Co-reasoning Languages.

人工言語・論理言語・制御自然言語・人間–AI共推論言語を、再現可能な形式試験・人間実験・AI実験・統計的手続きによって評価するための研究候補標準です。

## Current specification

AsciiDoc is the normative source format. `SFM-AVLE_3.6.0.adoc` is the entry point and includes the chapter files under `spec/3.6.0/`.

- [SFM-AVLE 3.6.0](./SFM-AVLE_3.6.0.adoc) — Research Candidate Standard
- Canonical calibration manifests: `spec/3.6.0/calibration/` (`CR-T/2.0.0`, `CR-S/2.0.0`, `AV-M/2.0.0`, `IL-A/2.0.0`; score mapping unchanged from 3.5.0 `*/1.0.1`, but certification semantics are not scalar-equivalent)
- Framework construct-validation reference suite: `validation/` (synthetic `CVL-1` evidence only)
- Executable reference benchmark/scoring harness: `reference/` (non-normative; SFM-AVLE 3.6.0)

## Development workflow

This repository uses **GitHub Flow**.

- `main` is the stable branch.
- Changes are made on short-lived `feature/*`, `fix/*`, `docs/*`, or `research/*` branches.
- Every substantive revision is proposed through a Pull Request.
- The specification version, normative changes, rationale, and validation impact must be described in the Pull Request.
- Direct changes to `main` are avoided after repository bootstrap.

See `AGENTS.md` and `CONTRIBUTING.md` for repository rules.
