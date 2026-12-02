# SFM-AVLE-LEXGEN/1.0.0 公開開発試験

[§22E](../../SFM-AVLE_3.9.0.adoc) の有限 `FORMAL-TEXT` 参照例。比較契約と正答表は測定前にコミット `6662d4bdc925e2332136baddea803ae1b673bc0f` で固定した。公開データ上の開発試験であり、設計者から隠した確認試験は今後行う。

## 比較契約

| ファイル | 内容 |
|---|---|
| [contract.json](contract.json) | 4方式、候補共通128 UTF-8バイト/試行、端点入力、合格判定、比較軸 |
| [benchmark.json](benchmark.json) | 同一物体について二つの既知属性を組み合わせる10課題、5つの対応既知・新規組合せペア |
| [gold.json](gold.json) | 候補の語形から独立した属性制約、項枠、全256世界の正答。世界は8 Boolean属性を `false, true` の辞書順で列挙 |
| [shared.json](shared.json) | 共有対象と属性順、Tavi規則、ロジバン属性対応、句の文法、共有符号の出所 |
| [lojban-syntax.json](lojban-syntax.json) | 固定公開PEGパーサーの全文消費、エラー、AST消費・切断の記録 |
| [results.json](results.json) | 全試行、層別分母・未定義状態・比較結果・ソースハッシュ |

端点は提示した物体の指示対象を共有する。送り手は意味刺激を受け取り、受け手には表層文字列・固定文脈・事前配布の規則を渡す。受け手の関数には項目ID、順位、正答、送り手のIRを渡さない。ローカル実行は端点の関数インターフェースとコードを監査できる。独立した被験者・環境の隔離が必要な試験では、別途プロセスや参加者の分離を要する。

ロジバンの句では `ge ... gi ...` に二つの属性を置き、各節の対象を `ti` で明示する。この研究用の属性写像を固定し、文法適合は [lojban_peg_rs の公開Playgroundビルド](https://github.com/xmeta/lojban-playground/blob/ec895fe922126b76b3e3b97a61b745e8d07c321a/docs/web/playground.html) で検査した。意味復元にはこの試験用の限定読解器を使い、独立に固定した256世界の正答で照合する。#73の汎用AST→意味IRは、この対応表の妥当性を拡張する際の検討対象となる。外部論理検証器は任意の補助証拠であり、特定の処理系との連携は要求しない。Taviは [#72の実装](../tavi/README.md) をそのまま使う。Taviのcompact索引は方式対照として事前配布し、構成性および生産性の対象から除く。

## 実測

| 方式 | 成功/対象 | 開発セットの新規組合せ成功/対象 | 復元した新規意味同値類数 / 対象数 | 平均/最大 UTF-8バイト |
|---|---:|---:|---:|---:|
| Tavi 0.1 構成語 | 10/10 | 5/5 | 5 / 5 | 4.0 / 4 |
| ロジバンの明示的な連言句 | 10/10 | 5/5 | 5 / 5 | 27.2 / 29 |
| 制御グロス句 | 10/10 | 5/5 | 5 / 5 | 20.0 / 23 |
| Taviの共有符号 | 10/10 | 5/5 | 非適用 | 5.2 / 8 |

§22Cの監査では10の正答署名が区別でき、最小ハミング距離は64だった。4方式それぞれ2,560セルで外延一致し、事前登録した単一対象の項枠を全課題で復元した。この固定契約での構成方式の費用frontはTavi構成語。費用は送信したUTF-8バイトのみを数える。空白は課金し、固定された受け渡し境界・共有対象・行区切りは送信しない。Taviは属性ペイロードを送信し、ロジバンは各節に対象を含む選択済みテンプレートを送信する。共有ファイルのサイズとソースのダイジェストは費用から独立に記録した。教材作成・学習・初回導入・修復・再利用の費用は未測定。

新規組合せは公開開発セット上の設計区分である。生産性の分母は新規層の意味同値類から全候補共通の既知・慣習クラスを引いて固定する。既知クラスの言い換えは新規性層の復元率に残す。適用範囲は固定対象と8属性の二項連言に限る。未見構造、新原子、慣習語義、定義導入・反復、複数の意味役割や量化、ロジバンの一般語形成（lujvo/rafsi、tanru、fu'ivla 等）は対象外。`EMPTY_DOMAIN` は登録した層の対象が空であることを示す。公式NGRや実用語彙の規模、言語全体の最適性、人間・AI・音声での性能、習得性、認証への実証は後続研究となる。

## 再現

リポジトリルートで Python 3.11+ を使用する。既存の参照ハーネスCIでは、固定結果の再計算と合成適合テストが回る。

```sh
PYTHONPATH=reference:. python -m research.lexgen.run --check
PYTHONPATH=reference:. python -m research.lexgen.run --observations > /tmp/lexgen-observations.json
PYTHONPATH=reference python -m sfm_avle_ref.lexgen \
  research/lexgen/contract.json research/lexgen/benchmark.json \
  research/lexgen/gold.json research/lexgen/shared.json /tmp/lexgen-observations.json \
  --expect-contract-sha256 c1909d61a5e07baf159c1982f3c986831c5b8b4fba5a05840181100db6f3f397
```

Node.js でPEG検査も再実行できる。HTMLと埋込WasmのSHA-256が固定値に一致しなければ中断する。通常のPython再現では公開成果物のダウンロードを必要とせず、保存済みのPEG検査記録を実際の送信文と照合する。

```sh
curl -fLsS https://raw.githubusercontent.com/xmeta/lojban-playground/ec895fe922126b76b3e3b97a61b745e8d07c321a/docs/web/playground.html -o /tmp/lexgen-playground.html
node research/lexgen/verify_lojban.mjs /tmp/lexgen-playground.html /tmp/lexgen-observations.json > /tmp/lexgen-syntax.json
cmp research/lexgen/lojban-syntax.json /tmp/lexgen-syntax.json
```

## 参照JSONの契約

- 契約・benchmark・正答・共有ファイルは上記の凍結形式を参照する。benchmarkの `items` は項目IDをキーとし、`stratum`、`context`、`meaning_class`、`stimulus` を持つ。同じ `meaning_class` は同じ有限外延と登録済みの項枠を持つ。構造は外延と独立に比較する。各正答の `signature` は観測条件数と同じ長さの `0`/`1` 列である。
- 観測JSONは `contract_sha256` と `candidates` を持つ。候補ごとに `receiver_inputs`、`shared_sha256`、全項目の `attempts` を持つ。項目ごとの `state` は `DECODED`、`INVALID_FORM`、`DECODE_FAILURE`、`AMBIGUOUS`、`NO_OUTPUT`、`NOT_RUN`、`UNSUPPORTED`。送信した場合の `message`、復号時の `decoded`（`signature`、`structure`、`arguments`）、任意の分解検査 `segmentation` を併記する。未観測の文字列・意味には `null` を渡す。
- 結果の `candidates.*.rows` は元の観測と判定、`cells` は全体および登録層の分母と診断値、`pareto` は方式別の適格候補・除外理由・非支配集合を持つ。費用と件数は固定予算下の出力と比較可能な軸で表示する。`EMPTY_DOMAIN`、`NOT_RUN`、`INCOMPLETE`、`NOT_APPLICABLE`、`GOLD_MISSING`、`ZERO_DENOMINATOR`、`PARTIAL_FIDELITY` の数値は `null`。計測が済んで成功0件なら、登録分母に対する0を報告する。
- 各診断値の集計は `kind`、`unit`、`state`、`numerator`、`denominator`、`value` を持つ。たとえば `productive_yield` は `count`、単位 `meaning-class`、分子は成功クラス数、分母は対象クラス数。`concept_novelty` は登録内容から得た既知クラス、重複候補、新規クラス候補を開示する。重複を含む新規層の項目や、共通の既知・慣習項目に正答が欠ける場合、そのセルの生産性は `GOLD_MISSING` とし、分母は `null`。未確定の生産性を含む候補は比較対象から外し、比較軸は保持する。
- `utf8_bytes` の `attempted_total`/`attempted_max` は観測済みの全送信の件数を分母にし、`mean`/`max` は忠実度をそろえた登録対象数を分母にする。`acquisition_and_reuse` は学習秒数・試行数、定義・修復・再利用のUTF-8バイトを別々に持つ。報告値が未定義であれば分子と値は `null`。未確定の分母も `null` とする。
- 参照評価器は記録した受信入力と共有資源のダイジェストを検証する。ログの真実性、受信者の独立性、公開問題を学習器が既に知っているかどうかは、実験設計と補助証拠で確認する。
