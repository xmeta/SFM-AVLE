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
