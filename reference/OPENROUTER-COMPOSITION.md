# PAIR-COMP の無料クラウド実験経路

PAIR-COMP/1.0.0 を明示的に選択する。初版のmanifest pinは `6243cde572a67dc36f5a86e9a31e9d88b43916a6509b449bc2fe59d5b34b0a13`（#50の両CI artifact・独立監査と一致）。9ファイル原本を `validation/empirical/corpora/pair-comp-1.0.0` に長期保管し、生成バイトと全ファイルが一致する場合のみ許可。既存PAIR-RELとは別protocol `PAIR-COMP-OPENROUTER-FREE/1.0.0`。既存のデフォルト選択はPAIR-RELのまま。

既存 [OPENROUTER-STUDY.md](OPENROUTER-STUDY.md) の手順のprepareに `--corpus-id PAIR-COMP/1.0.0 --schedule same-utc-day` を追加する。各arm96件、最大288件。全arm計画・原本・参照実装・モデル/provider・順序・設定を事前登録し、study digestを外部保管する。run-armには明示同意が必要、固定無料モデル、provider固定、価格上限0、fallback/再試行なし。同日UTC、各arm開始前に未開始分すべての実API残枠を要求（288/192/96）。日跨ぎ、期限切れ、通信障害、モデル/provider不一致、課金・usage異常は停止。手動残枠申告・daily-spacedはPAIR-COMPでは不可。キーや非公開入力を送らず、子adapterでも選択corpusの完全一致した公開項目だけを送信。既存の同日鮮度・送信検査を再利用。API残枠は予約ではなく同一キー維持・信頼ホスト時計を前提とする。実験はrun-arm経由のみで実行する。直接adapter CLIは信頼された操作者向けの内部・診断経路であり、指定時刻引数だけではAPI残枠照会やstudy markerの存在・真正性を証明しない。

全3 arm COMPUTEDの場合のみ対応比較。失敗・未完了は評価不能。元実験は元参照commitのまま監査可能だが、新しいadapter revisionとsource digestに変わるため旧bundleの再利用ではなく新規事前登録が必要。主評価はstrict canonical CMR完全復元。2命題と1命題の成功条件は異なるため旧PAIR-REL率との直接比較で難度や言語効果を同定しない。節別診断・生成ID/課金監査は別途検討する。単一モデル・固定順、限定文法、gold独立監査未実施、モデル実体未検証。正式C1/C3/CVL/認証なし。実験前に別途レビューを行う。

## 検証

CIのmock runnerで異なる正解・非一致・不正応答を持つ288件完走、各armで287/191/95件不足と手動申告の拒否、96を分母とした非対称対応表・差・全対応行を確認。既存のテスト専用HTTPS差替えhookを用い、実子adapter CLIの96件完走と2件目429停止・再開拒否、原本照合、保持応答・診断・summary再読込を検証する。異corpus・任意文・無同意・期限切れ拒否も検査する。実LLM試行ではない。
