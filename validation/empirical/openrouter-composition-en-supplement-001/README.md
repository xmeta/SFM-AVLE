# PAIR-COMP 英語単独追加実験 001

[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7211711404) / [開始記録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7211724273)。元実験の再開ではない。ERNIE 5.5 Flash Preview、Baidu、元と同じモデル指定・設定、96件、温度0、max_tokens1024、3.2秒以上の間隔、再試行なし。

2026-11-27T06:39:10.422729Z開始、06:39:56.071418Z終了。開始時API無料枠 used363/limit1000/remaining637。8件実行、7完全一致、8件目pair-comp-007がHTTP429で停止、88件未実行。NOT-ASSESSABLE、完全復元率null、元studyもNOT-ASSESSABLEのまま。成功7件のAPI報告 prompt3568/completion3122/total6690/cost0。429の具体的な制限理由は未確認。元実験の英語27成功と本追加7成功は重複項目を含み、合算して34種類の成功とはしない。全言語比較、欠測補完、認証効果なし。

原本17ファイル（bundle14、marker/report2、外部runner1）、派生summary1を区別して保存。indexでSHA-256照合。APIキーの完全一致とhex、保持stdoutに対する検査を実施済み。包括的な秘密監査ではない。

## オフライン再検証

**保存runnerは過去の実験証拠であり、summarize専用として扱う。prepare/runを再実行しない。** 排他性は結果ディレクトリ単位であり、別コピーでの実行を技術的に禁止するものではない。将来の推論には新規事前登録・査読済みの実行経路が必要。ハッシュ固定されたrunner原本は編集しない。

元参照commit 1d1a5a48e78dc9f6706a63a077ae8a10df72ae1b を別のclean checkoutに用意する。アーカイブはその外に置く。元参照checkoutをカレントディレクトリとして以下を実行する（ARCHIVEはこのディレクトリの絶対パス）。

    PYTHONPATH=reference python3 -B "$ARCHIVE/en-supplement-runner.py" summarize --bundle "$ARCHIVE/or-comp-en-supplement-001" --pin c2e912b51ddb55b4e17ee0129a8347c9c9caff4b98dce8db34658e22bf40d4cd

期待exit2、SUMMARYのJSON値が保存summary.jsonと一致。実機Python 3.14.6で確認済み。推論・APIキー不要。追加runnerは事前登録前の合成試験を通過したが独立査読は未実施。本PRでは原本として保存する。元の実験経路・主採点・正式仕様は変更しない。
