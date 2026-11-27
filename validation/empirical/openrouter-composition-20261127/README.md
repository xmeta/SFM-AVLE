# PAIR-COMP 実モデル予備実験 (2026-11-27)

公開開発用の限定文法 PAIR-COMP/1.0.0、or-comp-pilot-001。
[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7210636554) と [実行開始](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7210641145)。
ERNIE 5.5 Flash Preview、Baidu、mini→ja→en、温度0、max_tokens1024、各96項目、同一UTC日、再試行なし。

## 結果

| 言語 | 実行件数 | 完全一致 | 無効応答 | 通信障害 | 完全復元率 | API入力token | API出力token | API合計token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| mini | 96 | 93 | 3 | 0 | 0.96875 | 46848 | 57307 | 104155 |
| ja | 96 | 96 | 0 | 0 | 1 | 50160 | 48429 | 98589 |
| en | 28 | 27 | 0 | 1 | NOT-ASSESSABLE | 13766 | 11824 | 25590 |

全studyはNOT-ASSESSABLE、paired_comparisons=null。英語はpair-comp-027のHTTP429で停止、残り68件未実行。219件HTTP200、1件HTTP429。成功応答のAPI報告cost=0、独立請求確認ではない。英語使用量は途中までであり完成armと直接比較しない。miniの3件017/068/093はfinish_reason=length、NO-OUTPUT、completion_tokens=1024、stdout空。内部推論原因は不明。再試行・採点変更なし。

命題別診断はjaの各節各field96一致/0不一致/0評価不能、mini93一致/0不一致/3評価不能。enはarm未完のため対象外。structureのMATCHは対応可能のみ。原本25ファイル、派生診断1ファイル。archive-index.jsonで区別。API無料枠markerのusedは144→236→333で、実行件数との差は未解明。quotaは予約でも通信成功数でもない。

surface平均UTF-8 bytesはmini25、ja79、en60。表現の短さと全体token消費は同一ではない。単一モデル・固定順・限定文法・出力予算のもとでの観測。言語一般の優劣、因果的な難度・順序効果、C1/C3、CVL、認証を主張しない。

## 再検証

原本25ファイル（bundle18、marker/report6、summary1）をバイト単位で保全。派生診断は元原本とは区別。各ファイルのSHA-256をindexと照合する。原本・派生診断は現在のAPIキーの完全一致文字列・hex表現を検査済み（包括的秘密監査ではない）。

実行時の参照commit 1d1a5a48e78dc9f6706a63a077ae8a10df72ae1b を別のclean checkoutへ取得し、アーカイブはその外に置く。元参照checkoutから PYTHONPATH=reference python3 -B -m sfm_avle_ref.openrouter_study summarize --bundle BUNDLE --study-sha256 d59ec8408615b5f0e90a625ec5ff29054a01a5e4af344438b3b8dae3921ba543 --output NEW_REPORT を実行し、保存summaryとJSON値を比較する。期待終了コード2（NOT-ASSESSABLE）。BUNDLEは保存bundleの絶対パス、NEW_REPORTは新規出力パス。

診断は c657576343246021136fc948c09db28b828326c6 の validation/empirical/diagnose_comp_pilot.py を用いて --bundle BUNDLE --reference-checkout ORIGINAL_CHECKOUT を指定し、保存派生診断と比較する。snapshot digest fddd7933ded700a43a47882a77552efca1e8cc2512fa1d7e54dad55d15cb3605。実機Python 3.14.6で元集計・診断の再現を確認。ネットワーク推論・キー不要。独立モデル再現、gold監査、課金監査ではない。
