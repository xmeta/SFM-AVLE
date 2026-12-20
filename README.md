# SFM-AVLE

**Scientific Framework for Measuring Artificial, Verification, and Co-reasoning Languages**

人工言語・論理言語・制御自然言語・人間–AI 共推論言語を、再現可能な形式試験・人間実験・AI 実験・統計的手続きで評価するための研究候補標準です。評価対象から独立した規格として設計しており、特定候補の得点を上げるために基準を変更しません。

## クイックスタート

リポジトリ直下から以下のコマンドで、主要な検証とテストを実行できます（外部ライブラリは不要、Python 3.11 以上）。

```sh
# 構成妥当性検証（合成 CVL-1 スイート）
python3 validation/run_validation.py --check

# Tavi / Echo 系の単体テスト
PYTHONPATH=reference:. python3 -m unittest discover -s research/tavi -p 'test_*.py'

# Echo Refer 0.1 / 0.2 Compact の全数検証
PYTHONPATH=. python3 -m unittest reference/tests/test_echo_refer.py reference/tests/test_echo_refer_compact.py -v

# CI 選択ロジックのテスト
python3 -m unittest discover -s .github/scripts -p 'test_*.py'
```

## リポジトリ構成

| ディレクトリ | 役割 |
|---|---|
| `spec/` | 規範仕様の正本（AsciiDoc）。現行基準は `3.8.0`、最新ドラフトは `3.10.0-draft.2`。 |
| `reference/` | 非規範の参照ハーネス・採点器・回帰テスト群（`SFM-AVLE 3.8.0` 対象）。 |
| `research/` | 言語候補・比較実験・仕様ドラフトの作業領域（[案内](./research/README.md)）。 |
| `validation/` | 構成妥当性検証スイート（`CVL-1`）および実測アーカイブのオフライン監査（[案内](./validation/empirical/README.md)）。 |
| `.github/` | CI ワークフロー・テスト選択スクリプト・PR テンプレート。 |

## 現行仕様と最新ドラフト

* **現行基準（認証対象）：[SFM-AVLE 3.8.0](./SFM-AVLE_3.8.0.adoc)**
  * 校正マニフェスト：`spec/3.8.0/calibration/`（`CR-T/5.0.0`, `CR-S/5.0.0`, `AV-M/4.0.0`, `IL-A/4.0.1`, `AI-CERT-BENCH/1.0.0`）
  * 構成妥当性スイート：`validation/`（合成 `CVL-1` のみ。人間・AI・音声の実証を代替しません）
  * 参照ハーネス：`reference/`（非規範。シードコミット・監査・可搬証明に対応）
* **最新研究草案 [SFM-AVLE 3.10.0-draft.2](./SFM-AVLE_3.10.0.adoc)**
  * [日常会話の採点規則](./spec/3.10.0/23f-daily.adoc) と [8領域の公開課題](./spec/3.10.0/daily-items.adoc) を追加。基本表現・対話達成と使用頻度を反映した伝達費を分けて報告します。[報告要件と採点例](./spec/3.10.0/25b-daily-report.adoc) を参照してください。既存の認証とCLQI-3は維持します。
  * [正式採用の証拠と試験設計](./spec/3.10.0/25b-daily-report.adoc#daily-release-evidence) を明記。`python -m reference.daily_study reference/fixtures/daily/plan.json reference/fixtures/daily/observations.json` で合成例を再現できます。
  * 完全版はリポジトリ直下で `asciidoctor SFM-AVLE_3.10.0.adoc` により生成できます。
* **前段の仕様候補ドラフト：[SFM-AVLE 3.9.0-rc.5](./SFM-AVLE_3.9.0.adoc)**
  * §22B（比較の不確実性・外的妥当性契約）、§22C（意味仮説の識別可能性）、§22D（比較条件を限定した最適性）、§22E（語彙生成・意味合成）、§11B（形式的相互運用性と経験的性能の分離）を追加。認証基準は `3.8.0` のままです。
  * 関連ドキュメント：[診断リファレンス](./reference/DIAGNOSTICS.md) / [Target-use 実装](./research/target_use/README.md) / [§22E 語彙生成比較](./research/lexgen/README.md)

## 言語候補と規格化ドラフト

**[Tavi 入門・練習問題](./research/tavi/LEARN_TAVI.md)** ｜ [統合版の語彙表](./research/tavi/EVERYDAY.md)

Tavi Unified 0.2 は日常語・文法語177語と既存の16語根を使う実験用の文字構文。例えば `va pa doli tu mi pani` は「私に水を渡してください」。リポジトリ直下で `python -m research.tavi.unified` を実行すると入力文の構造を確認できます。人間による習得・聞き取り試験は未実施です。


* **[言語規格化に向けた推奨候補の整理](./research/tavi/CANDIDATE_SPEC_RECOMMENDATION.md)** — 検証済み証拠に基づく二層プロファイル構成（Core / Readable 層 ＋ Compact / Wire 層）の提案。
* **[Tavi / Echo 統合言語仕様ドラフト（v1.0.0-draft）](./research/tavi/SPEC_V1_DRAFT.md)** — EBNF・GF(16) 検査符号・適合契約・`Echo Refer 0.2 Compact` の定量比較。
* **[Tavi 0.1 の言語仕様と比較結果](./research/tavi/README.md)** — 6,560 意味の全数検査と下界比較。

### Tavi 0.1 の開発評価（SFM-AVLE 3.10.0-draft.2）

基本述語を圧縮すると平均音節数は38.32%減る。一方、1音節を置換したときに別の意味として受理される割合は大きく上がる。

| 公開開発課題 | 通常形 | Compact |
|---|---:|---:|
| 基本述語の完全復元 | 6,560 / 6,560 | 6,560 / 6,560 |
| F1相当・F2・F3相当（各100点換算） | 各100 | 各100 |
| 一様分布の平均音節数 | 5.334 | 3.290 |
| 1音節置換時の意味誤受理率 | 17.50% | 84.52% |

単一述語の機械試験に限定した値。実音声の誤り率は未測定。人間同士の基本表現・対話（DAILY）、実使用頻度を反映した効率、総合点（CLQI-3）は未採点。

[評価条件・再現方法](./research/tavi/BASELINE310.md) ・ [測定データ](./research/tavi/baseline310.json) ・ [誤受理の改善課題](https://github.com/xmeta/SFM-AVLE/issues/229)

### 改善版の開発結果

[保護付き形式](./research/tavi/PROTECTED.md) は6,560意味すべてを復元。従来と同じ16音節の体系で平均4.290音節、40音節に広げると平均3.744音節。両形式で計1,380,000件の単一音節置換をすべて検出した。

[日常会話の文法と例](./research/tavi/DIALOGUE.md) では公開16条件の対話状態・応答を機械検証した。頻度別の短縮で40発話が101→88音節（辞書共有時）。人間による成績は未測定。

[用途と中身を区別する造語](./research/tavi/CONCEPT_USE.md)では、水用のコップと水の入ったコップを区別し、追加説明で候補を絞り込める。公開の機械試験で一段24例・二段144例を確認した。

[意味解析から対話までの流れ](research/tavi/IR_CONTEXT.md) ｜ [会話内で概念を定義する](research/tavi/DEFINITIONS.md) ｜ [引用・宛先を含む発話の検査](research/tavi/SPOKEN.md) ｜ [短縮語の数と再送単位の比較](research/tavi/REPAIR_COST.md)

### 査読を受けた改善

[共通の型付き意味表現と日常の10例](./research/tavi/SEMANTIC.md)では、同じ物理属性を表す4形式を全6,560意味で照合した。[境界込みの費用](./research/tavi/STREAM_COST.md)は合成分布別に報告する。[量化の4式](./research/tavi/SCOPE_ORACLE.md)を識別するだけなら最小2世界。空関係を含め、任意の1世界の欠測にも耐える場合は最小5世界となる。これらは開発試験であり、認証得点は未算出。

## 研究方針と優先課題

公開開発試験は設計改善に使い、独立確認試験は設計や候補選択に流用しない形で分離しています。最適化は固定された利用条件と意味忠実度制約の範囲内でのみ行い、未測定の指標や総合最適性は主張しません。

* 測定妥当性と識別力：[#45](https://github.com/xmeta/SFM-AVLE/issues/45) / [#65](https://github.com/xmeta/SFM-AVLE/issues/65) / [#96](https://github.com/xmeta/SFM-AVLE/issues/96)
* 適用領域・外的妥当性：[#27](https://github.com/xmeta/SFM-AVLE/issues/27)
* 候補比較と人間・AI・音声の実証：[#77](https://github.com/xmeta/SFM-AVLE/issues/77) / [#97](https://github.com/xmeta/SFM-AVLE/issues/97) / [#98](https://github.com/xmeta/SFM-AVLE/issues/98)

※外部の論理検証器を使った既存実験は任意の補助証拠であり、特定処理系の接続・保守は本規格の受入条件ではありません。

## 開発フロー

本リポジトリは **GitHub Flow** を採用しています。

* `main` を安定ブランチとし、変更は `feature/*`・`fix/*`・`docs/*`・`refactor/*`・`research/*` などの短命ブランチで行います。
* 実質的な変更はすべて Pull Request 経由で提出し、対象仕様版・規範変更の有無・根拠・検証への影響を記載します。
* 詳細は [`AGENTS.md`](./AGENTS.md) および [`CONTRIBUTING.md`](./CONTRIBUTING.md) を参照してください。

## ライセンスと引用

本リポジトリは [MIT License](./LICENSE) の下で公開しています。引用メタデータは [`CITATION.cff`](./CITATION.cff) に記載しています。
