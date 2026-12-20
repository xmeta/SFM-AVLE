# Tavi 0.1 と SFM-AVLE の比較結果

[Unified 0.2 の型付き意味表現・10例](SEMANTIC.md) ｜ [頻度と境界を含む通信費用](STREAM_COST.md) ｜ [入門](LEARN_TAVI.md)

[3.10.0-draft.2 開発評価と再現手順](BASELINE310.md) — 基本述語の復元、圧縮と置換誤り、未採点項目。

Tavi は、観測した対象の性質を言い表し、質問できる小さな人工言語である。「大きくなく、滑らかで、発光しているもの」なら、通常形では `pisafa` と組み立てる。完全な文法、作用域、指示対象、発音、実行例は [言語仕様](LANGUAGE.md) にある。機械間で同じ意味を短く渡す用途には、別途合意する圧縮形式がある。

## 条件を固定した比較

SFM-AVLE-BOUNDED/1.0.0。比較契約は [SIGNED-CONJUNCTION-8/1.0](contract.json)、固定コミットは `7789fa3f394c975b43cd22ebd7bf42ee18ea71a5`。評価前に公開開発用ブランチで契約を固定し、実装と結果をその後のコミットに収録した。候補の設計には公開課題の知識を使った。独立した盲検試験は実施していない。

8個の性質それぞれに「指定なし・肯定・否定」がある。空条件を除いた **6,560意味** を等確率とし、対象の全256状態を正答の基準にした。費用は意味ごとに境界が既知の一語を送るときの音節数。符号器・復号器には共有済みの規則があり、メッセージごとの辞書・対象ID・形式の切替情報は渡さない。計算量と学習時間には順位付けの予算を設定していない。表の順位は全数合計の整数で決め、平均のみ丸めた。

| 形式 | 完全復元した意味数 | 真偽一致セル数 | 合計音節 | 平均音節 | 最大音節 |
|---|---:|---:|---:|---:|---:|
| 圧縮形式 | 6,560 | 1,679,360 | 21,584 | 3.290 | 4 |
| 固定4桁の16進表記 | 6,560 | 1,679,360 | 26,240 | 4.000 | 4 |
| Tavi の通常形 | 6,560 | 1,679,360 | 34,992 | 5.334 | 8 |

通常形は初見の語も性質ごとに分解できる比較対象、固定長は同じアルファベット・同じ意味番号で構造が単純な比較対象である。各形式で生成失敗、重複、復元失敗、真偽不一致はいずれも0。表の3方式の合計では圧縮形式が単独の `BEST-OBSERVED` である。

## 圧縮形式と下界

各性質を「指定なし=0、肯定=1、否定=2」とし、性質0を最下位とする8桁の3進数として読む。非空なので番号は1〜6,560になる。この順で、長さ優先・同じ長さなら辞書順の音節列を一つずつ割り当てる。辞書順は ka, ki, ta, ti, pa, pi, ma, mi, na, ni, sa, si, ra, ri, fa, fi。表を保存せずに整数の除算で双方向に計算できる。例えば「丸い」だけなら番号3なので圧縮形は `ta`、「赤くて丸い」なら番号4なので `ti`。通常形の `ti` は「丸くない」。形式の合意は復号の前提である。

長さ1〜3の非空列を全て使っても、16＋256＋4,096＝4,368意味までしか区別できない。残る2,192意味には少なくとも4音節が要る。等頻度なので、長い列を使いながら短い列を残す割当ては、両者を交換すれば合計を減らせる。従って単射全体に対する下界は 16＋2×256＋3×4,096＋4×2,192＝**21,584音節**、最大長の下界は4音節。圧縮形式は双方を達成するため、この契約の通信費について `CLASS-OPTIMAL` である。意味と符号語の対応を入れ替える同率解があり、最大長だけなら固定長も同率である。

## 利用条件と再現

送受信者は8性質の意味と順序、16音節、使用形式、メッセージ境界を共有する。ASCIIでは各音節は2バイト。各メッセージに1バイトの区切りを課す感度分析では、全件合計は順に49,728、59,040、76,544バイトとなる。境界を無償で得られない連続ストリームでの自己区切り符号や、短い概念に頻度が偏る場合には別の下界が必要になる。普通の会話の「質問か断定か」「何についてか」の伝達費もこの一語の外にある。

[結果JSON](results.json) に共有の評価器、通常形の文解釈器、圧縮実装のソースサイズを記録した。固定長の処理は評価器と圧縮実装の意味番号処理を使う。これらは配布物のサイズであり、最小復号器サイズや人の習得費用は未測定。未知課題での理解、人間・AIの共推論、聞き取り、SFM-AVLEのRequired指標が未測定のため、総合CLQI・認証・一般の人工言語間の総合順位は未確定である。

リポジトリ直下で以下を実行すると、公開された全意味の再評価と、例文・エラー処理の回帰検査ができる。外部ライブラリは不要（`scope_audit.py` の参照には `PYTHONPATH=reference` または `pip install -e reference` が必要）。

```sh
python research/tavi/evaluate.py
PYTHONPATH=reference python -m unittest discover -s research/tavi -p 'test_*.py'
```

ロジバンとの対称な対象共有・対象明示の比較と、16単音節記号の符号対照は [Issue #73 の再現検証](../lojban_tavi/README.md) にある。

## 主な関連ドキュメント・実装（案内）

| ファイル | 内容 |
|---|---|
| [THE_COMPLETE_TAVI_LANGUAGE.md](THE_COMPLETE_TAVI_LANGUAGE.md) | **CLL 形式の完全版リファレンス（音韻・形態・統語・意味・語用・符号）** |
| [LANGUAGE.md](LANGUAGE.md) | Tavi 0.1 の文法・意味・発音仕様 |
| [CANDIDATE_SPEC_RECOMMENDATION.md](CANDIDATE_SPEC_RECOMMENDATION.md) | 二層プロファイル構成の推奨案（規格化ドラフト） |
| [SPEC_V1_DRAFT.md](SPEC_V1_DRAFT.md) | Tavi / Echo 統合言語仕様ドラフト（v1.0.0-draft・EBNF） |
| `echo_refer.py` | Echo Refer 0.1 / 0.2（個体の一意導入・再参照・確認質問） |
| `echo_refer_compact.py` | Echo Refer 0.2 Compact（述語束 1 音節化・最大 54.5% 削減） |
| `echo_confirmation.py` | Echo Refer 確認プロトコル（保留・決選・確定前撤回、`#193`） |
| [SCOPE_ORACLE.md](SCOPE_ORACLE.md) | 量化順序・方向の最小2世界と空関係・欠測耐性付き5世界の全数オラクル（`#194`） |
| [roots/README.md](roots/README.md) | Tavi Tier 0 基本語根 16 語・項構造・スキーマ（`#205`） |
| [concepts/README.md](concepts/README.md) | 概念選定実験 01（LOGICAL-8 直交検査・[WORDNET.md](concepts/WORDNET.md)、`#206`） |
| [concepts/SCOPE.md](concepts/SCOPE.md) | Tavi Scope 0.1（量化順序・欠測・許可/実行可能性の 3 音節識別、`#207`） |
| [concepts/JOIN.md](concepts/JOIN.md) | Tavi Scope Join 0.1（2 文の条件結合、`#211`） |
| [concepts/CONTEXT.md](concepts/CONTEXT.md) | Tavi Scope Context 0.1（文と判定用記録の一括伝送・文脈共有、`#213`） |
| [concepts/BINDING.md](concepts/BINDING.md) | Tavi Binding 0.1（Tier 0 語根と Scope の統合・対象役割伝送、`#214`） |
| [concepts/CHAIN.md](concepts/CHAIN.md) | Tavi Chain 0.1（文をまたぐ型付き参照と音節数による形式選択、`#215`） |
| [NUMBERS.md](NUMBERS.md) | Tavi Number 0.1（4 進正準リテラル・`Fraction` 四則演算・比較・計数量化、`#217`） |
| [COMMON_PANEL.md](COMMON_PANEL.md) | Tavi 共通課題 0.1（構文復元と答えの一致を分離した診断、`#218`） |
| [../lojban_tavi/NUMBER_RESULTS.md](../lojban_tavi/NUMBER_RESULTS.md) | `NUMBER-DEV-1` ロジバン限定形 vs Tavi 比較結果（[契約](../lojban_tavi/NUMBER_PROTOCOL.md)、`#219`） |
