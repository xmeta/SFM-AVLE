# ローカル実験原本の読み取り専用再検証

`audit_local_study.py` は #56 の固定参照commit ad4ae4f212981a6da50f84135db8ce82fd1b00ee で作成したローカルPAIR-REL/PAIR-COMP bundle・保存結果のための補助監査。参照実装・採点・実行中の実験は変更しない。別のclean checkoutを用意する。外部事前登録されたstudy SHA-256を指定すること。

```sh
python -B validation/empirical/audit_local_study.py \
  --bundle /path/to/study-bundle --results /path/to/study-results \
  --reference-checkout /path/to/original-checkout \
  --study-sha256 REGISTERED_SHA256
```

bundle/resultsの全bytesを二重取得し、非regular/symlinkを拒否、私有snapshotで元verify_bundle/validate_report/comparisonsを再実行。確定summaryの入力・arm report hash・状態・分母・対応表・retentionを照合し、保存した時間の合計を表示。全armの成功と確定summaryが揃う場合のみCOMPUTED。summaryが存在しない場合はNO-FINAL-REPORT（稼働中か中断済みかは区別不能）で比較null。例外による未検証reportはhashのみ保存・採点しない。例外時の異常なsummary（例: publish失敗後のretention不整合）は監査失敗とし、再実験しない。取得中に原本の追加/変更が観測された場合は監査だけを再実行できる。原本への書込みなし、後から追加された結果はsnapshotに含まれない。出力コード0は監査成功でありstudy成功を意味しない。2は監査失敗。診断stderr原本や上限超過stdout、実token usageは取得しない。独立gold/モデル同定、認証効果なし。信頼された環境での再検証でありOSネットワーク隔離は保証しない。

合成テストは元runnerで288件完走と192件障害停止の報告を作成し、同じ監査で再計算する。最終summary欠落時の比較抑止、率/保持stdout/外部pinの改変、余分ファイル/symlinkの拒否を検証。fixtureは実モデルではない。
