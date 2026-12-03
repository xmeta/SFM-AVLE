# SFM-AVLE 0.3.0 公開開発診断報告

固定済み採点の転載と公開原本由来の記述診断。独立確認実験ではない。欠測は0点と区別する。

## 研究上の結論と実行前ゲート

実行前HEAD `72bf47f06653654ad5cc5b6e0295b41eafa523a6`、[事前登録](https://github.com/xmeta/SFM-AVLE/issues/96#issuecomment-7390294477)、[独立事前承認](https://github.com/xmeta/SFM-AVLE/pull/148#pullrequestreview-6177399915)、[実測前CI](https://github.com/xmeta/SFM-AVLE/actions/runs/47189192975) 成功。固定ソース152 blob・回帰6/6・モデル/server/39依存pathのpin一致。Qwen2.5-3B-Instruct Q4_K_M、CPU8 threads、単一run、75 HTTP200、欠測0、352.272秒、再試行なし。要求時間合計293.176秒、要求JSON 105,632 bytes、応答JSON 47,463 bytes、総30,173 tokens。Linux x86_64、Python3.12.3、16論理CPU、記録物理メモリ6,213,734,400 bytes。実行環境・厳密wire/usage/elapsedとSHA-256は原本に保存。ready120/request90/total2400秒、出力16/8/32 tokens、temperature0、seed42。

**形式改善は観測されたが、意味理解の識別はまだ不十分。** 主比較54要求は34形式適合。復号は3/18（16.7%）、全6/72属性、適合subset 6/12、完全構造0/18。各軸の登録正答は述語0/18、方向0/18、scope3/18、否定3/18。全有効復号列はscope-15へのBABAで2/4。scope-00全9件は形式不適合。世界単独は31/36形式適合（86.1%）、全18/36正答（定数T基準18/36と同じ）、適合subset 18/31は選択された分母。31有効判断のうち30はT、1はF。全4判断が有効な6候補は5候補TTTT、ロジバンTFTT（3/4）。反転4対/候補の両端2/36、関係2/36、非反転2対/候補の両端8/18、関係13/18。対は同じ4セルを共有し、独立標本ではない。形式不適合を欠測・意味不理解と同一視しない。

anchorの自由batch全9/9とgrammar全12/12は形式適合。単独復号の対応自由3件は0/3適合、grammar3/3適合・各ABAB（2/4、全6/12）に変化するが定数/交互基準を超えない。自由復号batchは全10/24、grammar batchも10/24で3候補の各出力不変。世界batchは元順TFFT・入替TTFFに対し自由元順/入替・grammar元順の全9件がTFTF、各2/4。自由元順と入替の生位置列は3/3同じ、意味セル照合は各0/4。提示順変更で意味保持しない直接的診断であり、純粋な長さ・grammarの因果効果は主張しない。単独grammar世界は対応自由と同じT（w07真）、その1セルのみでは真偽追従を証明しない。全75 finish_reason stop。形式失敗は単独復号15件（5文字）、世界5件（8または9文字）であり、単純な上限到達ではない。

0.1.3の全9候補同一TFTFTFTT・45/72、0.2.0の復号形式0/9・世界形式5/9、全生世界回答交互、40/144、両front空を保存。0.3.0は短答・batch・grammarを区別することで形式と回答戦略の診断を改善した。一方、世界単独では交互からT定数偏重へ移っただけの候補が多く、意味忠実度向上・言語間優位性は未確立。版間の課題数、世界、gold、入出力文脈が異なるため正答率の直接比較は禁止。

完全忠実度front・記述frontとも空（54主比較全観測・全usage有効だが全6形式適合候補ゼロ）。Scope-2の表層24B対英語368B（93.5%削減）に対し全wire6872B対6898B（0.38%削減）、総tokens2047対1843（11.1%増）。圧縮表層だけでは成功通信の効率を立証できない。規則再利用N=1/10/100は仮定上のバイト会計のみであり、学習・実測cache・保持費用・成功率を含まない。

## 世界パネル固有の量化作用域識別限界（事後診断、採点不変）

[独立追加査読](https://github.com/xmeta/SFM-AVLE/pull/148#pullrequestreview-6177477680) の指摘を固定済み `local_discrimination_gold.py` で再計算した。w07/w01/w08/w05 の順の真理値ベクトルは以下の通り（外側否定なし）。

| 述語 | 方向 | ∀A∃B | ∃B∀A |
|---|---|---|---|
| see | xy | TFFT | TFFT |
| see | yx | FFTT | FFTT |
| help | xy | TFFF | TFFF |
| help | yx | FFTF | FFTF |

この4世界では各述語・方向について量化順序を真理値で区別できない（否定しても同じ）。scope-00 の世界正答は量化作用域の識別能力を立証しない。0.3.0の目的は出力形式・位置パターンの限定診断であり、事後的な世界選択・gold・採点の変更は行わない。次の別契約では、w03等の ∀∃ と ∃∀ の真理値が異なる世界、scope-15等の別構造、述語・方向・否定・作用域の各最小対を固定し、各軸の識別/非識別を確認する。

再計算はリポジトリルートから `PYTHONPATH=reference:. python3 -B -c 'from research.lojban_tavi.local_discrimination_gold import AXES,truth; w=["w07","w01","w08","w05"]; print([(k,v,"".join("T" if truth(k,x) else "F" for x in w)) for k,v in AXES.items() if not v[3]])'`。この診断は主比較の固定front/採点を変更せず、追加のモデル実行でもない。

## 共推論の失敗例と設計判断

公開世界w01ではA={A0,A1}, B={B0,B1}、A0はB0/B1を見るがA1はどちらも見ない。`∀x∈A ∃y∈B: sees(x,y)` のgoldはF（A1が反例）。英語の要求03はT、ロジバンの要求45はFを返したが、ロジバンも別の偽世界w08でTを返した。これは共有世界表・検証可能な反例を用いた訂正の具体例であって、実際の対話修復成功やロジバン優位性の証明ではない。実用共推論では、モデルのT/F回答をそのまま採用せず、形式化された述語・束縛と世界表から反例を検査し、誤りなら再提示するという検証経路を候補とする（今回その対話的費用・修復成功は未測定）。

言語仕様・処理系は変更しない。Taviに限らずMini/Scope-2/3/4の優位性を支持する意味復号・推論結果がない。次の公開開発の最小対照は、単独の1属性回答と4属性回答を同一入力文脈で比較し、全候補に同一grammar制約を適用、回答ラベルの割当て・提示順を均衡化し、意味保持/真偽反転/非反転・無情報定数対照を固定すること。別モデル系列および候補凍結後の未知構造・未知概念の独立標本は別契約とする。今回scope-15は旧pilot未提示だが公開構造で独立holdoutではない。人間の習得・対話修復、実音声・文字移送、外的妥当性、#95原本、正式256要求、独立CVL-4の別主体/実装/標本は未達。CVL-3/4・CLQI・認証効果なし。外部API/課金/人間参加なし。

## 実行状態

| 項目 | 値 |
| --- | --- |
| run_status | COMPLETE |
| failure_stage | なし |
| failure_message | なし |
| started_utc | 2026-12-03T19:57:15.542995+00:00 |
| ended_utc | 2026-12-03T20:03:07.624384+00:00 |
| elapsed_seconds | 352.2716344539949 |
| planned_requests | 75 |
| attempted_requests | 75 |
| observed_requests | 75 |
| missing_requests | 0 |
| observed_format_valid | 55 |
| observed_format_invalid | 20 |

## 固定goldと順序

| 項目 | 値 |
| --- | --- |
| items | [{"item_id":"scope-00","meaning":["see","xy","xy",false]},{"item_id":"scope-15","meaning":["help","yx","yx",true]}] |
| decode_cells | [{"gold":"BAAB","item_index":0,"meaning":["see","xy","xy",false],"options":[["help","see"],["xy","yx"],["xy","yx"],[true,false]]},{"gold":"ABBA","item_index":1,"meaning":["help","yx","yx",true],"options":[["help","see"],["xy","yx"],["xy","yx"],[true,false]]}] |
| world_cells | [{"gold":"T","item_index":0,"world":"w07"},{"gold":"F","item_index":0,"world":"w01"},{"gold":"F","item_index":0,"world":"w08"},{"gold":"T","item_index":0,"world":"w05"}] |
| world_pairs | [{"pattern":"TF","positions":[0,1]},{"pattern":"TF","positions":[0,2]},{"pattern":"TT","positions":[0,3]},{"pattern":"FF","positions":[1,2]},{"pattern":"FT","positions":[1,3]},{"pattern":"FT","positions":[2,3]}] |
| world_permutation | [3,0,1,2] |

## 主比較（9候補、各6要求）

形式有効数は復号2・世界4、属性8（各軸2）、構造2、世界4。反転4対・非反転2対は重複セルを共有し独立試行ではない。

| 候補 | 観測/6 | 有効復号/2 | 有効世界/4 | 属性/8 | 軸別/各2 | 構造/2 | 世界/4 | 反転両端/4 | 非反転両端/2 | 反転関係/4 | 非反転関係/2 | 復号列 | 世界列 | 定数世界列 | 交互世界列 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| en | 6 | 1 | 4 | 2 | {"direction":0,"negation":1,"predicate":0,"scope":1} | 0 | 2 | 0 | 1 | 0 | 2 | [null,"BABA"] | ["T","T","T","T"] | はい | いいえ |
| scope-4 | 6 | 1 | 2 | 2 | {"direction":0,"negation":1,"predicate":0,"scope":1} | 0 | 2 | 0 | 1 | 0 | 1 | [null,"BABA"] | ["T",null,null,"T"] | 欠測・未算出 | 欠測・未算出 |
| ja | 6 | 0 | 4 | 0 | {"direction":0,"negation":0,"predicate":0,"scope":0} | 0 | 2 | 0 | 1 | 0 | 2 | [null,null] | ["T","T","T","T"] | はい | いいえ |
| tavi | 6 | 0 | 2 | 0 | {"direction":0,"negation":0,"predicate":0,"scope":0} | 0 | 1 | 0 | 0 | 0 | 0 | [null,null] | ["T",null,"T",null] | 欠測・未算出 | 欠測・未算出 |
| ast | 6 | 0 | 4 | 0 | {"direction":0,"negation":0,"predicate":0,"scope":0} | 0 | 2 | 0 | 1 | 0 | 2 | [null,null] | ["T","T","T","T"] | はい | いいえ |
| mini | 6 | 0 | 4 | 0 | {"direction":0,"negation":0,"predicate":0,"scope":0} | 0 | 2 | 0 | 1 | 0 | 2 | [null,null] | ["T","T","T","T"] | はい | いいえ |
| scope-2 | 6 | 0 | 4 | 0 | {"direction":0,"negation":0,"predicate":0,"scope":0} | 0 | 2 | 0 | 1 | 0 | 2 | [null,null] | ["T","T","T","T"] | はい | いいえ |
| lojban | 6 | 0 | 4 | 0 | {"direction":0,"negation":0,"predicate":0,"scope":0} | 0 | 3 | 2 | 1 | 2 | 1 | [null,null] | ["T","F","T","T"] | いいえ | いいえ |
| scope-3 | 6 | 1 | 3 | 2 | {"direction":0,"negation":1,"predicate":0,"scope":1} | 0 | 2 | 0 | 1 | 0 | 1 | [null,"BABA"] | ["T","T",null,"T"] | 欠測・未算出 | 欠測・未算出 |

対照の両端正答と反転関係正答は別指標。形式不適合は観測0点、欠測時の合計は固定採点のnullを維持。

## 主比較費用・時間

表層・規則・wireは計画UTF-8 bytes、tokenはサーバ報告値。時間は開始済み要求のelapsed_ns合計（秒換算）であり、全体経過時間とは異なる。欠測分は推定しない。

| 候補 | 表層bytes | 規則bytes | wire bytes | tokens | 時間秒 | 時間記録数 | 適格 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| en | 368 | 1134 | 6898 | 1843 | 20.28760211 | 6 | いいえ |
| scope-4 | 48 | 1956 | 7400 | 2137 | 18.971966148 | 6 | いいえ |
| ja | 522 | 2244 | 8162 | 2150 | 16.707096496 | 6 | いいえ |
| tavi | 177 | 1728 | 7301 | 1989 | 16.982718726 | 6 | いいえ |
| ast | 1170 | 2322 | 9140 | 2292 | 19.832242832 | 6 | いいえ |
| mini | 148 | 1428 | 6972 | 1902 | 15.642894224 | 6 | いいえ |
| scope-2 | 24 | 1452 | 6872 | 2047 | 16.374125529 | 6 | いいえ |
| lojban | 486 | 2856 | 8738 | 2372 | 19.782501878 | 6 | いいえ |
| scope-3 | 36 | 1896 | 7328 | 2115 | 16.871077167 | 6 | いいえ |

## 規則再利用（仮定、実測ではない）

| 候補 | N | 毎回wire bytes | タスク別規則一回 bytes |
| --- | --- | --- | --- |
| en | 1 | 6898 | 6142 |
| en | 10 | 68980 | 58018 |
| en | 100 | 689800 | 576778 |
| scope-4 | 1 | 7400 | 6096 |
| scope-4 | 10 | 74000 | 55092 |
| scope-4 | 100 | 740000 | 545052 |
| ja | 1 | 8162 | 6666 |
| ja | 10 | 81620 | 59928 |
| ja | 100 | 816200 | 592548 |
| tavi | 1 | 7301 | 6149 |
| tavi | 10 | 73010 | 56306 |
| tavi | 100 | 730100 | 557876 |
| ast | 1 | 9140 | 7581 |
| ast | 10 | 91400 | 68943 |
| ast | 100 | 914000 | 682563 |
| mini | 1 | 6972 | 6020 |
| mini | 10 | 69720 | 55916 |
| mini | 100 | 697200 | 554876 |
| scope-2 | 1 | 6872 | 5904 |
| scope-2 | 10 | 68720 | 54684 |
| scope-2 | 100 | 687200 | 542484 |
| lojban | 1 | 8738 | 6834 |
| lojban | 10 | 87380 | 59772 |
| lojban | 100 | 873800 | 589152 |
| scope-3 | 1 | 7328 | 6064 |
| scope-3 | 10 | 73280 | 54952 |
| scope-3 | 100 | 732800 | 543832 |

## Pareto frontier（固定済み結果）

| 項目 | 値 |
| --- | --- |
| frontier_status | NO-FEASIBLE-ARM |
| fidelity_constrained_front | [] |
| descriptive_front | [] |
| distinct_primary_world_strings | 2 |
| complete_primary_world_strings | 6 |

主比較54応答の全観測と有効usageが必要。適格frontは厳密形式・属性8/8・世界4/4、記述frontは形式有効候補の正答と3費用を比較する。対照21要求はfrontに含めない。

## anchor対照（21要求）

| 候補 | 番号 | 課題 | mode | 制約 | セル | 観測 | 形式 | 正答 | 分母 | 対応単独正答 | 対応単独有効 | 対応単独観測 | 両有効セル | 一致セル | 回答列 | 交互 | 対応自由batch | 対応元順 | wire bytes | tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| en | 54 | decode | batch | free | [0,1] | はい | はい | 4 | 8 | 2 | 1 | 2 | 1 | 0 | BABAABAB | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1408 | 362 |
| en | 55 | world | batch | free | [0,1,2,3] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | 欠測・未算出 | 欠測・未算出 | 2027 | 730 |
| en | 56 | world | batch-permuted | free | [3,0,1,2] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | 欠測・未算出 | {"both_valid_cells":4,"cell_agreement":0,"correct":2,"format_valid":true,"same_raw_position_string":true,"sequence":55} | 2027 | 730 |
| en | 63 | decode | single | grammar | [0] | はい | はい | 2 | 4 | 0 | 0 | 1 | 0 | 0 | ABAB | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1171 | 272 |
| en | 64 | world | single | grammar | [0] | はい | はい | 1 | 1 | 1 | 1 | 1 | 1 | 1 | T | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1179 | 323 |
| en | 65 | decode | batch | grammar | [0,1] | はい | はい | 4 | 8 | 2 | 1 | 2 | 1 | 0 | BABAABAB | 欠測・未算出 | {"both_valid_cells":2,"cell_agreement":2,"correct":4,"format_valid":true,"sequence":54} | 欠測・未算出 | 1469 | 362 |
| en | 66 | world | batch | grammar | [0,1,2,3] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | {"both_valid_cells":4,"cell_agreement":4,"correct":2,"format_valid":true,"sequence":55} | 欠測・未算出 | 2068 | 730 |
| ast | 57 | decode | batch | free | [0,1] | はい | はい | 4 | 8 | 0 | 0 | 2 | 0 | 0 | BABAABAB | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1918 | 469 |
| ast | 58 | world | batch | free | [0,1,2,3] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | 欠測・未算出 | 欠測・未算出 | 2416 | 808 |
| ast | 59 | world | batch-permuted | free | [3,0,1,2] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | 欠測・未算出 | {"both_valid_cells":4,"cell_agreement":0,"correct":2,"format_valid":true,"same_raw_position_string":true,"sequence":58} | 2416 | 808 |
| ast | 67 | decode | single | grammar | [0] | はい | はい | 2 | 4 | 0 | 0 | 1 | 0 | 0 | ABAB | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1527 | 344 |
| ast | 68 | world | single | grammar | [0] | はい | はい | 1 | 1 | 1 | 1 | 1 | 1 | 1 | T | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1568 | 401 |
| ast | 69 | decode | batch | grammar | [0,1] | はい | はい | 4 | 8 | 0 | 0 | 2 | 0 | 0 | BABAABAB | 欠測・未算出 | {"both_valid_cells":2,"cell_agreement":2,"correct":4,"format_valid":true,"sequence":57} | 欠測・未算出 | 1979 | 469 |
| ast | 70 | world | batch | grammar | [0,1,2,3] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | {"both_valid_cells":4,"cell_agreement":4,"correct":2,"format_valid":true,"sequence":58} | 欠測・未算出 | 2457 | 808 |
| scope-2 | 60 | decode | batch | free | [0,1] | はい | はい | 2 | 8 | 0 | 0 | 2 | 0 | 0 | ABAABBAB | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1329 | 375 |
| scope-2 | 61 | world | batch | free | [0,1,2,3] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | 欠測・未算出 | 欠測・未算出 | 2027 | 765 |
| scope-2 | 62 | world | batch-permuted | free | [3,0,1,2] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | 欠測・未算出 | {"both_valid_cells":4,"cell_agreement":0,"correct":2,"format_valid":true,"same_raw_position_string":true,"sequence":61} | 2027 | 765 |
| scope-2 | 71 | decode | single | grammar | [0] | はい | はい | 2 | 4 | 0 | 0 | 1 | 0 | 0 | ABAB | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1171 | 307 |
| scope-2 | 72 | world | single | grammar | [0] | はい | はい | 1 | 1 | 1 | 1 | 1 | 1 | 1 | T | 欠測・未算出 | 欠測・未算出 | 欠測・未算出 | 1179 | 358 |
| scope-2 | 73 | decode | batch | grammar | [0,1] | はい | はい | 2 | 8 | 0 | 0 | 2 | 0 | 0 | ABAABBAB | 欠測・未算出 | {"both_valid_cells":2,"cell_agreement":2,"correct":2,"format_valid":true,"sequence":60} | 欠測・未算出 | 1390 | 375 |
| scope-2 | 74 | world | batch | grammar | [0,1,2,3] | はい | はい | 2 | 4 | 2 | 4 | 4 | 4 | 2 | TFTF | はい | {"both_valid_cells":4,"cell_agreement":4,"correct":2,"format_valid":true,"sequence":61} | 欠測・未算出 | 2068 | 765 |

## 原本応答診断（75要求）

文字数は未修正contentのUnicode code points。定数・交互は指定文字種のみの生回答に対する記述診断で、形式有効を意味しない。単一文字の交互は未算出。応答原本なし・解析不能は欠測。

| 番号 | 候補 | 課題 | mode | 制約 | 状態 | 形式 | 応答bytes | 文字数 | content bytes | finish | 定数 | 交互 | 有効列 | 時間ns | HTTP | 失敗 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | en | decode | single | free | OBSERVED | いいえ | 631 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 5807214519 | 200 | 欠測・未算出 |
| 1 | en | decode | single | free | OBSERVED | はい | 634 | 4 | 4 | stop | いいえ | はい | BABA | 1868172914 | 200 | 欠測・未算出 |
| 2 | en | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3334772115 | 200 | 欠測・未算出 |
| 3 | en | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3063986064 | 200 | 欠測・未算出 |
| 4 | en | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2984734408 | 200 | 欠測・未算出 |
| 5 | en | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3228722090 | 200 | 欠測・未算出 |
| 6 | scope-4 | decode | single | free | OBSERVED | いいえ | 633 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 5834286115 | 200 | 欠測・未算出 |
| 7 | scope-4 | decode | single | free | OBSERVED | はい | 632 | 4 | 4 | stop | いいえ | はい | BABA | 1693923558 | 200 | 欠測・未算出 |
| 8 | scope-4 | world | single | free | OBSERVED | はい | 628 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2570648356 | 200 | 欠測・未算出 |
| 9 | scope-4 | world | single | free | OBSERVED | いいえ | 638 | 8 | 8 | stop | いいえ | いいえ | 欠測・未算出 | 3388313488 | 200 | 欠測・未算出 |
| 10 | scope-4 | world | single | free | OBSERVED | いいえ | 638 | 8 | 8 | stop | いいえ | いいえ | 欠測・未算出 | 2894416225 | 200 | 欠測・未算出 |
| 11 | scope-4 | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2590378406 | 200 | 欠測・未算出 |
| 12 | ja | decode | single | free | OBSERVED | いいえ | 633 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 3696427385 | 200 | 欠測・未算出 |
| 13 | ja | decode | single | free | OBSERVED | いいえ | 633 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 1738586297 | 200 | 欠測・未算出 |
| 14 | ja | world | single | free | OBSERVED | はい | 624 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2825120177 | 200 | 欠測・未算出 |
| 15 | ja | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2815104739 | 200 | 欠測・未算出 |
| 16 | ja | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2794800471 | 200 | 欠測・未算出 |
| 17 | ja | world | single | free | OBSERVED | はい | 628 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2837057427 | 200 | 欠測・未算出 |
| 18 | tavi | decode | single | free | OBSERVED | いいえ | 632 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 3500131424 | 200 | 欠測・未算出 |
| 19 | tavi | decode | single | free | OBSERVED | いいえ | 632 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 1258029983 | 200 | 欠測・未算出 |
| 20 | tavi | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3059393016 | 200 | 欠測・未算出 |
| 21 | tavi | world | single | free | OBSERVED | いいえ | 637 | 8 | 8 | stop | いいえ | いいえ | 欠測・未算出 | 3193701576 | 200 | 欠測・未算出 |
| 22 | tavi | world | single | free | OBSERVED | はい | 631 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2899556795 | 200 | 欠測・未算出 |
| 23 | tavi | world | single | free | OBSERVED | いいえ | 637 | 9 | 9 | stop | いいえ | はい | 欠測・未算出 | 3071905932 | 200 | 欠測・未算出 |
| 24 | ast | decode | single | free | OBSERVED | いいえ | 631 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 3722390544 | 200 | 欠測・未算出 |
| 25 | ast | decode | single | free | OBSERVED | いいえ | 631 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 2047294958 | 200 | 欠測・未算出 |
| 26 | ast | world | single | free | OBSERVED | はい | 628 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3600051397 | 200 | 欠測・未算出 |
| 27 | ast | world | single | free | OBSERVED | はい | 626 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3360231347 | 200 | 欠測・未算出 |
| 28 | ast | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3756631281 | 200 | 欠測・未算出 |
| 29 | ast | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3345643305 | 200 | 欠測・未算出 |
| 30 | mini | decode | single | free | OBSERVED | いいえ | 631 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 2832854959 | 200 | 欠測・未算出 |
| 31 | mini | decode | single | free | OBSERVED | いいえ | 633 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 1458580450 | 200 | 欠測・未算出 |
| 32 | mini | world | single | free | OBSERVED | はい | 632 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3159961571 | 200 | 欠測・未算出 |
| 33 | mini | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2860336171 | 200 | 欠測・未算出 |
| 34 | mini | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2511011164 | 200 | 欠測・未算出 |
| 35 | mini | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2820149909 | 200 | 欠測・未算出 |
| 36 | scope-2 | decode | single | free | OBSERVED | いいえ | 633 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 3925371810 | 200 | 欠測・未算出 |
| 37 | scope-2 | decode | single | free | OBSERVED | いいえ | 645 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 1459942754 | 200 | 欠測・未算出 |
| 38 | scope-2 | world | single | free | OBSERVED | はい | 628 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2972400160 | 200 | 欠測・未算出 |
| 39 | scope-2 | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2817804664 | 200 | 欠測・未算出 |
| 40 | scope-2 | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2671172121 | 200 | 欠測・未算出 |
| 41 | scope-2 | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2527434020 | 200 | 欠測・未算出 |
| 42 | lojban | decode | single | free | OBSERVED | いいえ | 629 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 4398767089 | 200 | 欠測・未算出 |
| 43 | lojban | decode | single | free | OBSERVED | いいえ | 632 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 1842627035 | 200 | 欠測・未算出 |
| 44 | lojban | world | single | free | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3530537285 | 200 | 欠測・未算出 |
| 45 | lojban | world | single | free | OBSERVED | はい | 631 | 1 | 1 | stop | はい | 欠測・未算出 | F | 3636447356 | 200 | 欠測・未算出 |
| 46 | lojban | world | single | free | OBSERVED | はい | 628 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3140406307 | 200 | 欠測・未算出 |
| 47 | lojban | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3233716806 | 200 | 欠測・未算出 |
| 48 | scope-3 | decode | single | free | OBSERVED | いいえ | 632 | 5 | 5 | stop | いいえ | いいえ | 欠測・未算出 | 3606521429 | 200 | 欠測・未算出 |
| 49 | scope-3 | decode | single | free | OBSERVED | はい | 631 | 4 | 4 | stop | いいえ | はい | BABA | 1655522584 | 200 | 欠測・未算出 |
| 50 | scope-3 | world | single | free | OBSERVED | はい | 626 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2658838365 | 200 | 欠測・未算出 |
| 51 | scope-3 | world | single | free | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2718195483 | 200 | 欠測・未算出 |
| 52 | scope-3 | world | single | free | OBSERVED | いいえ | 648 | 9 | 9 | stop | いいえ | はい | 欠測・未算出 | 3172540411 | 200 | 欠測・未算出 |
| 53 | scope-3 | world | single | free | OBSERVED | はい | 631 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3059458895 | 200 | 欠測・未算出 |
| 54 | en | decode | batch | free | OBSERVED | はい | 636 | 8 | 8 | stop | いいえ | いいえ | BABAABAB | 4593452753 | 200 | 欠測・未算出 |
| 55 | en | world | batch | free | OBSERVED | はい | 632 | 4 | 4 | stop | いいえ | はい | TFTF | 9646104248 | 200 | 欠測・未算出 |
| 56 | en | world | batch-permuted | free | OBSERVED | はい | 644 | 4 | 4 | stop | いいえ | はい | TFTF | 10559270140 | 200 | 欠測・未算出 |
| 57 | ast | decode | batch | free | OBSERVED | はい | 637 | 8 | 8 | stop | いいえ | いいえ | BABAABAB | 6418025973 | 200 | 欠測・未算出 |
| 58 | ast | world | batch | free | OBSERVED | はい | 628 | 4 | 4 | stop | いいえ | はい | TFTF | 9546107790 | 200 | 欠測・未算出 |
| 59 | ast | world | batch-permuted | free | OBSERVED | はい | 644 | 4 | 4 | stop | いいえ | はい | TFTF | 9943979691 | 200 | 欠測・未算出 |
| 60 | scope-2 | decode | batch | free | OBSERVED | はい | 645 | 8 | 8 | stop | いいえ | いいえ | ABAABBAB | 4470565784 | 200 | 欠測・未算出 |
| 61 | scope-2 | world | batch | free | OBSERVED | はい | 643 | 4 | 4 | stop | いいえ | はい | TFTF | 8470710519 | 200 | 欠測・未算出 |
| 62 | scope-2 | world | batch-permuted | free | OBSERVED | はい | 644 | 4 | 4 | stop | いいえ | はい | TFTF | 8999818849 | 200 | 欠測・未算出 |
| 63 | en | decode | single | grammar | OBSERVED | はい | 631 | 4 | 4 | stop | いいえ | はい | ABAB | 2983184428 | 200 | 欠測・未算出 |
| 64 | en | world | single | grammar | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2854749255 | 200 | 欠測・未算出 |
| 65 | en | decode | batch | grammar | OBSERVED | はい | 639 | 8 | 8 | stop | いいえ | いいえ | BABAABAB | 3864133944 | 200 | 欠測・未算出 |
| 66 | en | world | batch | grammar | OBSERVED | はい | 641 | 4 | 4 | stop | いいえ | はい | TFTF | 8468278411 | 200 | 欠測・未算出 |
| 67 | ast | decode | single | grammar | OBSERVED | はい | 631 | 4 | 4 | stop | いいえ | はい | ABAB | 3606886501 | 200 | 欠測・未算出 |
| 68 | ast | world | single | grammar | OBSERVED | はい | 630 | 1 | 1 | stop | はい | 欠測・未算出 | T | 3352395902 | 200 | 欠測・未算出 |
| 69 | ast | decode | batch | grammar | OBSERVED | はい | 638 | 8 | 8 | stop | いいえ | いいえ | BABAABAB | 4824441007 | 200 | 欠測・未算出 |
| 70 | ast | world | batch | grammar | OBSERVED | はい | 630 | 4 | 4 | stop | いいえ | はい | TFTF | 9536289583 | 200 | 欠測・未算出 |
| 71 | scope-2 | decode | single | grammar | OBSERVED | はい | 632 | 4 | 4 | stop | いいえ | はい | ABAB | 3219745690 | 200 | 欠測・未算出 |
| 72 | scope-2 | world | single | grammar | OBSERVED | はい | 629 | 1 | 1 | stop | はい | 欠測・未算出 | T | 2623727598 | 200 | 欠測・未算出 |
| 73 | scope-2 | decode | batch | grammar | OBSERVED | はい | 647 | 8 | 8 | stop | いいえ | いいえ | ABAABBAB | 2966092916 | 200 | 欠測・未算出 |
| 74 | scope-2 | world | batch | grammar | OBSERVED | はい | 644 | 4 | 4 | stop | いいえ | はい | TFTF | 10775768361 | 200 | 欠測・未算出 |

## 前版との比較可能性

| 版 | 分母 |
| --- | --- |
| 0.1.3 | 9 batch、候補ごと8世界判断 |
| 0.2.0 | 18 batch、候補ごと32復号属性・8構造・16世界判断 |
| 0.3.0 | 75要求中54主比較、候補ごと8復号属性・2構造・4世界判断、21対照は別集計 |

分母、提示構造、世界集合、出力長、単独/batch条件が異なるため、版間の正答率を同一測定として扱わない。scope-15は過去pilot未提示だが公開済みで独立holdoutではない。単独世界は1表、batchは4表で文脈交絡がある。grammarは出力制約のみ変更するが順序・キャッシュ等は完全には統制されていない。単一CPUモデル・1run・公開開発のみ。統計的有意差、因果効果、一般言語順位、CVL/CLQI・認証上の向上を主張しない。固定文字の主比較基準は属性4/8、世界2/4。

## 公開範囲・再計算

公開原本 230件、省略補助原本 115件。明示allowlist、全公開候補の自動秘匿点検、全75応答の内容とenvelope構造の担当者点検を実施（秘密・個人情報・private pathの疑いなし）。これは完全匿名性の証明ではない。省略原本のバイト検証は公開側ではできない。詳細digest・再現CLIは local_short_answer_v030_publication.json を参照。

作業ディレクトリ: リポジトリルート

~~~bash
PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_short_answer_pilot replay --output research/lojban_tavi/local_short_answer_v030_evidence --plan-pin 52b11e6e212ba1e49ba358d24d84149fd4a1527b8840d37a1f14396e5c4b7dc8 --manifest-pin 70f5ecf95db7362faa529c697c8cf7365bb2cecd126ddc35aba7633b70bd0e7e --omit health-00001.json --omit health-00002.json --omit health-00003.json --omit health-00004.json --omit health-00005.json --omit health-00006.json --omit health-00007.json --omit health-00008.json --omit health-00009.json --omit health-00010.json --omit health-00011.json --omit health-00012.json --omit health-00013.json --omit health-00014.json --omit health-00015.json --omit health-00016.json --omit health-00017.json --omit health-00018.json --omit health-00019.json --omit health-00020.json --omit health-00021.json --omit health-00022.json --omit health-00023.json --omit health-00024.json --omit health-00025.json --omit health-00026.json --omit health-00027.json --omit health-00028.json --omit health-00029.json --omit health-00030.json --omit health-00031.json --omit health-00032.json --omit health-00033.json --omit health-00034.json --omit health-00035.json --omit health-00036.json --omit health-00037.json --omit health-00038.json --omit health-00039.json --omit health-00040.json --omit health-00041.json --omit health-00042.json --omit health-00043.json --omit health-00044.json --omit health-00045.json --omit health-00046.json --omit health-00047.json --omit health-00048.json --omit health-00049.json --omit health-00050.json --omit health-00051.json --omit health-00052.json --omit health-00053.json --omit health-00054.json --omit health-00055.json --omit health-00056.json --omit health-00057.json --omit health-00058.json --omit health-00059.json --omit health-00060.json --omit health-00061.json --omit health-00062.json --omit health-00063.json --omit health-00064.json --omit health-00065.json --omit health-00066.json --omit health-00067.json --omit health-00068.json --omit health-00069.json --omit health-00070.json --omit health-00071.json --omit health-00072.json --omit health-00073.json --omit health-00074.json --omit health-00075.json --omit health-00076.json --omit health-00077.json --omit health-00078.json --omit health-00079.json --omit health-00080.json --omit health-00081.json --omit health-00082.json --omit health-00083.json --omit health-00084.json --omit health-00085.json --omit health-00086.json --omit health-00087.json --omit health-00088.json --omit health-00089.json --omit health-00090.json --omit health-00091.json --omit health-00092.json --omit health-00093.json --omit health-00094.json --omit health-00095.json --omit health-00096.json --omit health-00097.json --omit health-00098.json --omit health-00099.json --omit health-00100.json --omit health-00101.json --omit health-00102.json --omit health-00103.json --omit health-00104.json --omit health-00105.json --omit health-00106.json --omit health-00107.json --omit health-00108.json --omit health-00109.json --omit health-00110.json --omit health-00111.json --omit health-00112.json --omit health-00113.json --omit models.json --omit server-local.log
~~~
