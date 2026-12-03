# Local information discrimination 0.5.0 — 実行禁止の設計案

Status: DRAFT-NOT-AUTHORIZED. 非規範・PUBLIC-DEVELOPMENT。
Issue #98 / Empirical Language Optimization — Phase I。#95、正式256要求、CVL-3/4、認証の代替ではない。

## 目的と固定親

0.4.0 は readiness 停止で0/144観測である。その原本・契約・否定的結果を変更しない。
本設計は0.4.0の144要求を辞書ごと完全保持し、新たに情報を除いた対照36要求を末尾に置く。
親plan SHA-256 9dcbc9b35a6fa1158f669b8c409f5dfd543c2da25a4c3d9ba5302702b63ae770、
親manifest SHA-256 1970f784601e21d57a69f567bf1645e9c313dd261bcd22c9ffd4a356c640e207。

## 測定条件

9候補 en, ja, lojban, tavi, mini, ast, scope-2, scope-3, scope-4。
旧主比較18（自由回答・原順batch）、旧対照126（grammar、置換順、単独）を維持。
追加36は候補×課題(decode/world)×制約(free/grammar)。原順の各条件に一対一対応する。
decodeは表層のみを同一の [WITHHELD] に置換。worldは世界表、世界ID、表層を除去し同一の [WITHHELD] に置換。
規則、選択肢、行ID、target順、回答形式、モデル、max_tokensを維持する。grammarのみが対応free/grammar間の差。
追加順のseedは2026120405。既存規則に明示的なパネルIDやgoldが見つかれば生成を拒否するが、漏洩不在の完全保証ではない。

## 判定

旧採点を保持（正確なASCII AB/TF列、指定長、finish_reason stop、tool callsなし、修復なし）。
観測された形式不適合は厳密0点。通信・envelope停止後はMISSING/null。
無情報行には意味正答を付与しない。固定潜在ラベルとの一致数を latent_label_matches として報告し、意味正答はnull。
順序追従は両順が形式適合、セル再整列一致満点、両順正答満点の場合のみ。
無情報超過は両形式適合、原順正答が潜在ラベル一致を厳密に超え、かつ半数を超える場合のみ。
強い開発証拠は同一候補の両課題・両制約で上記2条件と世界10対の両端・関係全正答を要求。
判定は論理積：一つでも確定した失敗があれば NOT-SUPPORTED、失敗がなく不明条件があれば INCOMPLETE、全条件成立時のみ SUPPORTED-FIXED-PANEL。
欠測条件数、失敗条件数、欠測要求sequenceを別記する。NOT-SUPPORTEDでも欠測がある場合は全条件観測済みを意味せず、一般意味能力の否定でもない。
同点、欠測、形式不適合による比較不能は意味能力の不在の証拠としない。
世界対はセルを共有する。固定命題の世界変化nonflipと否定の同一世界flipを区別する。
frontは旧18主比較のみ、全主比較観測・usage有効を要求。完全忠実度frontは8/8属性・16/16世界判断と両形式適合を要求。
未完了frontはINCOMPLETE/nullであり、到達可能候補なしの空集合とは異なる。

## 費用・承認

設計案は180 POST以下、生成上限5760 tokens、予定wire 442066 bytes、context 4096、要求90秒、総3600秒。
実測の通信、token、時間は未観測。起動期限は未固定。従来120秒の停止に加えて、300秒GET-only診断も失敗した。
起動安定化、全要求について実際のchat template/tokenizerによるcontext確認、固定契約・モデル・gold・公開範囲・停止規則の登録、独立事前査読、CI、個別実行承認が必要。
本draftでは EXECUTION_READY=False かつ manifest.ready_seconds=null。実評価のCLIは拒否する。
承認後の別固定HEADで実行条件を確定する。現draftのhashは正式事前登録ではない。実測は一回、再試行なし。
非公開のhealth、models、server log、ローカル絶対パス等は公開しない。実測後は明示allowlistで原本とhash/inventoryを公開し、限定replayと独立事後査読を別に実施する。

## オフライン再現

リポジトリルートで、新規のplan/manifest出力先を指定する。

```sh
PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_information_pilot prepare --plan /tmp/v050-draft-plan.json --manifest /tmp/v050-draft-manifest.json
PYTHONPATH=reference:. python3 -B -m unittest discover -s reference/tests -p 'test_local_information_*.py' -v
```

prepareは既存ファイルを上書きしない。合成テストは実モデル評価ではない。
旧144は比較設計を保持するためであり、0.4.0の観測値とのペア比較ではない。
公開goldやIDの記憶、短い入力、規則、末尾実行、キャッシュ、補集合、位置戦略等の交絡を排除しない。
単一モデル・固定有限パネルの記述的診断であって、一般意味能力、因果効果、統計的有意差、独立科学再現を主張しない。
未知primitive、人間学習、音声、対話、外的妥当性等は別の実験契約が必要。
言語変更は実測が支持する場合のみ別版で行う。支持しない場合は否定的結果を保存する。

研究実装のmain統合と実験実行は別ゲートである。独立査読者が実行禁止の研究コードを正式承認し、必須CIが成功した場合のみ統合できる。統合しても EXECUTION_READY=False、ready_seconds=null、個別承認なしという状態は変わらない。
停止後の所有プロセス終了待ちは最大5秒ずつのTERM/KILL待ちとし、終了確認できない場合もend/summaryを保存する。
cleanup.status=UNCONFIRMED は受入失敗であり、観測済み回答を欠測へ書き換えない。run_status=COMPLETE は全180観測の意味に限定し、cleanup未確認ならexit2とする。
所有leaderの終了は全子孫の終了保証ではない。残留疑いは追加実行を停止する。旧runnerは変更しない。

## 固定ドラフトの再現と公開境界

`local_information_draft_lock.json` は現在の実行禁止draftのcanonical plan/manifestのSHA-256・サイズ・source pinsと9候補の予定主比較費用を記録する。
このlockは正式事前登録でなく、正式契約の期限・実行承認を設定しない。完全なplan/manifestは上記prepareで生成し、lockに照合できる。
回帰テストではlockのexact bytesを再生成して検証する。旧144要求は親planと完全一致し、追加36は別分母。

replayはCOMPLETE/STOPPEDの状態・停止段階・失敗コード・attempt prefix・HTTP状態・envelope失敗の整合を確認する。
inventoryは全wire、plan、manifest、startを必須とし、登録外ファイル・非通常ファイルを拒否する。
`local_information_publication.build_publication` は原本を変更せず、明示allowlistのexact bytes、SHA-256、Git blob SHA-1、size、公開mappingを返す。
health、models、server-local.logは公開しない。省略原本のhash/sizeはメタデータであり公開限定replayで省略bytesは検証されない。
全原本replayと公開限定replayの一致、inventory、秘匿ヒューリスティック検査を要求し、秘匿検査失敗時は公開停止。
公開前に人手のexact-byte点検も必要。合成fixtureは明示synthetic-only扱い、実runの観測としない。
現draftの実行禁止は公開用APIにも適用する。実行・公開は正式な別ゲートを経る。

費用の機械可読集計は `local_information_costs` がverified replayから別生成する。
予定wire、attemptした予定wire、捕捉したresponse bytes、要求wall time、server報告usageを分離する。
実際の通信送信量は測定していないためnull。全観測費用は全対象観測・有効usage時のみ、部分観測の費用は別記。
意味正答と潜在ラベル一致を別キーにし、定数/交互回答診断は有効な複数判断列のみを対象とする。
N=1/10/100の再利用は初期説明を一度だけ送る仮定のバイト計数であって、実測された学習・cache・推論費用ではない。
公開原本から費用報告を再生成する場合は、publicationのreplay pinsと全omit指定を同じく用い、repository-relative pathで
下記のようにpublication manifestからすべての省略名を引き継ぐ（PYTHONPATH=reference:.、publication manifestは将来の実run後のみ存在）。

```python
import json
import subprocess
from pathlib import Path
m = json.loads(Path("research/lojban_tavi/local_information_v050_publication.json").read_bytes())
argv = ["python3", "-B", "-m", "research.lojban_tavi.local_information_costs",
        "--evidence", "research/lojban_tavi/local_information_v050_evidence",
        "--plan-pin", m["plan_sha256"], "--manifest-pin", m["manifest_sha256"],
        "--output", "v050-cost-report.json"]
for name in sorted(m["omitted_records"]):
    argv.extend(["--omit", name])
subprocess.run(argv, check=True)
```

現段階で実測原本・実測費用報告は存在しない。run_status=NOT-RUN、frontier_status=INCOMPLETE、両front=null。

## 科学的解釈と設計仮説（実測前）

旧0.3.0で観測された形式不適合・定数/交互回答は、表層圧縮のみを最適化しても意味理解を保証できないことを示す限定的な警告である。
0.4.0は0観測なので新しい言語優位性を与えない。0.5.0の180要求はこの欠測を置換せず、新しい比較を意図する。
予算上、復号2構造は全4属性が補集合であり、世界16判断のうち10対はセルを共有する。
定数/交互列と同一位置列の算術的半数はモデルの実測無情報性能とは異なる。
全4軸は設計上識別可能だが、モデルによる識別は未測定。無情報超過が成立しても記憶、規則、ID、時間順・cache交絡を排除できない。

予定主比較（復号8属性と世界16判断の2要求）のコスト例：

| 候補 | 表層UTF-8 B | 規則UTF-8 B | wire UTF-8 B |
|---|---:|---:|---:|
| en | 1281 | 378 | 5351 |
| ja | 1803 | 748 | 6243 |
| lojban | 1500 | 952 | 6144 |
| tavi | 552 | 576 | 4820 |
| mini | 472 | 476 | 4640 |
| ast | 3505 | 763 | 8716 |
| scope-2 | 72 | 484 | 4248 |
| scope-3 | 108 | 632 | 4432 |
| scope-4 | 144 | 652 | 4488 |

Scope-2の表層はenより約94%短いが、wireでは約21%短いにとどまる。これは固定課題の予定費用差であって、忠実度を満たす優位性ではない。
検証すべき仮説は「明示的な束縛・役割・否定の手掛かりによる意味識別の改善が規則・wire・token増分を上回るか」、
「出力制約が形式だけを改善するか、意味識別も改善するか」、「無情報条件の位置依存を超えるか」である。
前者の候補設計変更は、今回の実測によって具体的な誤り軸が示された場合のみ別版・別評価契約で行う。
実測がない現時点でTavi・Mini・Scope・ロジバンのいずれも選抜・棄却しない。人間学習・音声・未知概念・誤り耐性は別の測定契約が必要。

### 共推論の形式例（モデル・人間との対話実測ではない）

固定world pairのw03、axis-05/axis-11はscope-05/07で、述語see、方向yx、文全体否定を固定し作用域だけを変える。
A={A0,A1}、B={B0,B1}、R(b,a)を「bがaを見る」とする。
w03でR(B1,A0)とR(B0,A1)のみ成立すると、NOT FORALL a EXISTS b R(b,a) はF、
NOT EXISTS b FORALL a R(b,a) はTである。各Aを見るBは存在するが、両Aを同時に見るBは存在しないためである。
一方w02のaxis-01/axis-04は同じ命題の作用域nonflip対でF/Fになる。
この反例は「同じ真偽が出たこと」と「意味が同じであること」を区別し、共同検証者が作用域誤読を指摘する形式例である。
実際の共同推論の成功率、修復時間、認知・通信費用は未測定。認証・独立CVL-4への加点なし。
