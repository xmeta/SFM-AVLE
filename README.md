# SFM-AVLE

Scientific Framework for Measuring Artificial, Verification, and Co-reasoning Languages.

人工言語・論理言語・制御自然言語・人間–AI共推論言語を、再現可能な形式試験・人間実験・AI実験・統計的手続きによって評価するための研究候補標準です。

## Current specification

AsciiDoc is the normative source format. `SFM-AVLE_3.8.0.adoc` is the entry point and includes the chapter files under `spec/3.8.0/`.

- [SFM-AVLE 3.8.0](./SFM-AVLE_3.8.0.adoc) — Research Candidate Standard
- Canonical calibration manifests: `spec/3.8.0/calibration/` (`CR-T/5.0.0`, `CR-S/5.0.0`, `AV-M/4.0.0`, `IL-A/4.0.1`; portable certification identity + `AI-CERT-BENCH/1.0.0`)
- Framework construct-validation reference suite: `validation/` (synthetic `CVL-1` evidence only)
- Executable reference benchmark/scoring harness: `reference/` (non-normative; targets SFM-AVLE 3.8.0, including hidden-seed commitment/audit and portable certification support)

## 最新の仕様候補 3.9.0-rc.5

- [SFM-AVLE 3.9.0-rc.5](./SFM-AVLE_3.9.0.adoc) — §22Bで比較の不確実性・外的妥当性契約、§22Cで意味仮説の識別可能性、§22Dで比較条件を限定した最適性、§22Eで語彙生成・意味合成、§11Bで形式的相互運用性とエコシステム依存の性能の分離を扱う。認証基準は3.8.0。
- [Target-use / 外的妥当性の限定研究実装](./research/target_use/README.md) — 実利用への外挿は未実証。
- [Diagnostic reference implementation](./reference/DIAGNOSTICS.md) — independent-cluster comparison and conservative fidelity frontier.
- [§22Eの仕様と再現例](./research/lexgen/README.md) — Tavi、ロジバン、句と共有符号の比較。
- [Tavi 0.1 の言語仕様と比較結果](./research/tavi/README.md) — §22Dを使い、意味の完全復元と一語の通信費の下界を全数検査した例。

## 研究方針

SFM-AVLEは候補言語・論理処理系から独立した評価規格です。Taviは規格の有用性を検証し、評価結果を言語設計へ反映するための候補の一つです。ロジバンを含む他候補も共通条件で評価し、特定候補の得点を上げるために規格を変更しません。

次の優先課題は、測定妥当性と識別力（[#45](https://github.com/xmeta/SFM-AVLE/issues/45)）、適用領域・外的妥当性（[#27](https://github.com/xmeta/SFM-AVLE/issues/27)）、独立した課題による候補比較と人間・AI・音声の実証（[#65](https://github.com/xmeta/SFM-AVLE/issues/65)、[#77](https://github.com/xmeta/SFM-AVLE/issues/77)）です。公開開発試験は設計改善に用い、独立確認試験は設計や候補選択に使わない形で明確に分離します。候補の最適化は固定された利用条件と意味忠実度制約の範囲内で行い、未測定の指標や総合最適性は主張しません。

外部論理検証器を利用した既存実験は任意の補助証拠です。特定処理系の接続・保守は本規格の受入条件ではありません。

## Language candidate recommendation

- [言語規格化に向けた推奨候補の整理（ドラフト）](./research/tavi/CANDIDATE_SPEC_RECOMMENDATION.md) — 形式証拠・有限全数検査にもとづく二層プロファイル構成（`Tavi 0.1` + `Echo Refer 0.1` コア / 機械間コンパクト符号）の提案。

## License & Citation

This repository is licensed under the [MIT License](./LICENSE). Citation metadata is available in [`CITATION.cff`](./CITATION.cff).

## Development workflow

This repository uses **GitHub Flow**.

- `main` is the stable branch.
- Changes are made on short-lived `feature/*`, `fix/*`, `docs/*`, or `research/*` branches.
- Every substantive revision is proposed through a Pull Request.
- The specification version, normative changes, rationale, and validation impact must be described in the Pull Request.
- Direct changes to `main` are avoided after repository bootstrap.

See `AGENTS.md` and `CONTRIBUTING.md` for repository rules.
