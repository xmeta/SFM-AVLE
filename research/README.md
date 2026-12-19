# 研究・実験ディレクトリ案内（`research/`）

本ディレクトリは、SFM-AVLE の規範仕様とは分離された**非規範の研究・試作・比較実験**を格納しています。まず目的別に以下の入口ドキュメントを参照してください。

| サブディレクトリ | 主な内容 | 入口ドキュメント |
|---|---|---|
| `tavi/` | Tavi 0.1、Echo Refer 0.1 / 0.2 Compact、統合仕様ドラフト、有限下界検査 | [tavi/README.md](./tavi/README.md) |
| `lojban_tavi/` | ロジバンと Tavi の共通条件比較、ローカル実モデル試行（`0.1.x`〜`0.4.0`） | [lojban_tavi/README.md](./lojban_tavi/README.md) / [MATCHED_SCOPE.md](./lojban_tavi/MATCHED_SCOPE.md) |
| `target_use/` | §22B.4 対象用途・外的妥当性の限定研究実装 | [target_use/README.md](./target_use/README.md) |
| `lexgen/` | §22E 語彙生成・意味合成の再現比較 | [lexgen/README.md](./lexgen/README.md) |

* 論文アウトライン（執筆中・未検証）：[RESEARCH_MANUSCRIPT_DRAFT.md](./RESEARCH_MANUSCRIPT_DRAFT.md)
* 言語規格化の推奨構成：[tavi/CANDIDATE_SPEC_RECOMMENDATION.md](./tavi/CANDIDATE_SPEC_RECOMMENDATION.md)
* `lojban_tavi/local_information_gpu_*` は特定ローカル環境の起動診断に関する退避候補ファイル群です（[#185](https://github.com/xmeta/SFM-AVLE/issues/185)）。
