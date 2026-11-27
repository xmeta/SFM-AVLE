# OpenRouter PAIR-REL empirical pilot archive (2026-11-27)

公開開発用の限定文法 PAIR-REL/1.0.0 の初回実モデル観測。正式 C1/C3、CVL、認証への昇格なし。

## 事前登録・結果

- [Issue #45](https://github.com/xmeta/SFM-AVLE/issues/45)
- [or-pilot-001 事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7207267859) / [結果](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7207278179): Gemma 4 31B、1件目 HTTP 429、NOT-ASSESSABLE。
- [or-pilot-002 事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7207358667) / [結果](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7207367740): Ling 3.2 Flash、1件目 HTTP 429、NOT-ASSESSABLE。
- [or-pilot-003 事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7207413270) / [結果](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7207611973): ERNIE 5.5 Flash Preview、Baidu、全144件完了、COMPUTED。

各studyの固定入力bundle、attempt marker、report、summaryの原本バイト列を保存した。archive-index.json はこれらのSHA-256一覧。失敗研究も保存し、選択的再試行なし。評価外の単発接続診断はIssueに記録。

| 言語 | 完全一致/48 | 平均コードポイント | 平均UTF-8バイト | API入力token | API出力token | API合計token | API報告料金 USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| ja | 45 | 13 | 39 | 20076 | 14602 | 34678 | 0 |
| en | 48 | 29.5 | 29.5 | 19776 | 15607 | 35383 | 0 |
| mini | 48 | 11 | 11 | 19032 | 20952 | 39984 | 0 |

対応2×2（両方正解、Aのみ、Bのみ、両方不正解）: ja/en=(45,0,3,0)、ja/mini=(45,0,3,0)、en/mini=(48,0,0,0)。差は順に -0.0625, -0.0625, 0。jaの3件は025/029/045で negated:false 欠落。厳密CMR不一致を意味理解の失敗と直ちに同一視しない。

表現長はsurfaceのみ、API tokenは言語仕様・指示・出力を含む。miniはsurfaceが短いが総tokenは最小でない。C3の測定ではない。有限集合・単一モデル・固定順1回の観測で、言語一般、統計的同値、共同推論の優位を示さない。gold独立監査・モデル実体・backend drift・説明言語・事前学習・順序・tokenizer等の未統制あり。cost=0はAPI報告のみ。最終無料counter used=141/remaining=859と144成功transportの差は未解明。

## ネットワークなしの再検証

原本を変更せず、実行時の参照コミット 61dda2e021311bf5cdfedf0a2ec69e2aa89b9317 を別checkoutに取得する。アーカイブはそのcheckoutの外に置く。Python 3.14.6で実行した（元CIは3.11/3.12）。各ファイルのSHA-256をarchive-index.jsonと照合する。実行時の参照checkoutからPYTHONPATH=referenceとして、python3 -m sfm_avle_ref.openrouter_study summarize --bundle BUNDLE --study-sha256 DIGEST --output NEW_REPORT を実行する。BUNDLEは各studyディレクトリの絶対パス、DIGESTはindexのstudy_manifest_sha256の対応値、NEW_REPORTは既存原本と異なる新しいパスとする。保存summaryとJSON値を比較する。001・002はNOT-ASSESSABLE（exit 2）、003はCOMPUTED（exit 0）が期待値。APIキーや推論通信は不要。

これは保存された観測の同一参照による再検証であり、独立した実モデル再現実験ではない。
