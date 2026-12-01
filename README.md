# SFM-AVLE

Scientific Framework for Measuring Artificial, Verification, and Co-reasoning Languages.

人工言語・論理言語・制御自然言語・人間–AI共推論言語を、再現可能な形式試験・人間実験・AI実験・統計的手続きによって評価するための研究候補標準です。

## Current specification

AsciiDoc is the normative source format. `SFM-AVLE_3.8.0.adoc` is the entry point and includes the chapter files under `spec/3.8.0/`.

- [SFM-AVLE 3.8.0](./SFM-AVLE_3.8.0.adoc) — Research Candidate Standard
- Canonical calibration manifests: `spec/3.8.0/calibration/` (`CR-T/5.0.0`, `CR-S/5.0.0`, `AV-M/4.0.0`, `IL-A/4.0.1`; portable certification identity + `AI-CERT-BENCH/1.0.0`)
- Framework construct-validation reference suite: `validation/` (synthetic `CVL-1` evidence only)
- Executable reference benchmark/scoring harness: `reference/` (non-normative; targets SFM-AVLE 3.8.0, including hidden-seed commitment/audit and portable certification support)

## 最新の仕様候補 3.9.0-rc.3

- [SFM-AVLE 3.9.0-rc.3](./SFM-AVLE_3.9.0.adoc) — §22Bで比較の不確実性、§22Cで意味仮説の識別可能性、§22Dで比較条件を限定した最適性、§22Eで語彙生成・意味合成を扱う。認証基準は3.8.0。
- [Diagnostic reference implementation](./reference/DIAGNOSTICS.md) — independent-cluster comparison and conservative fidelity frontier.
- [§22Eの仕様と再現例](./research/lexgen/README.md) — Tavi、ロジバン、句と共有符号の比較。
- [Tavi 0.1 の言語仕様と比較結果](./research/tavi/README.md) — §22Dを使い、意味の完全復元と一語の通信費の下界を全数検査した例。

## Development workflow

This repository uses **GitHub Flow**.

- `main` is the stable branch.
- Changes are made on short-lived `feature/*`, `fix/*`, `docs/*`, or `research/*` branches.
- Every substantive revision is proposed through a Pull Request.
- The specification version, normative changes, rationale, and validation impact must be described in the Pull Request.
- Direct changes to `main` are avoided after repository bootstrap.

See `AGENTS.md` and `CONTRIBUTING.md` for repository rules.
