# CI実行方針

#102。変更範囲に応じて必要な検証を選び、旧PRの重複実行を停止する。既存の試験内容・認証・規範仕様は変更しない。

- PR: merge commitのbase/head親を照合し、baseと実際のcheckoutの差分をNUL区切りで取得する。renameは旧・新パスの両方を判定する。削除も含める。GitHub changed-files APIの件数制限を使わない。
- main push: before/afterで統合結果を検証。shallow checkoutでbeforeが得られない場合は全検証。mainの異なるpushをキャンセルしない。
- 手動 workflow_dispatch と週次（UTC日曜18:23）は全検証。別ブランチpushだけでは起動しない。PRの最新runのみを残す。PRからmainへの統合後の再検証は意図的に維持する。
- CI設定、仕様、校正/fixture/共有入力、未知パス、差分取得失敗・親不一致では全検証。分類器のテストが失敗した場合はCI失敗とする。
- スイートごとの選択・成功・skipをvalidation-resultで区別し、必要なjobの失敗・cancel・unexpected skipを成功として扱わない。将来branch protectionを設定する場合はこの最終jobを検討する（本変更では保護設定を変更しない）。
- referenceのPython 3.11/3.12、構成妥当性・全scope計画・artifact等、比較、過去原本監査、parityは従来と同じ手順。target-useは独立job内で両Pythonを実行し、生成結果も比較する。archive/parityはworkflow_call化し単独triggerを廃止する。
- 現在の依存関係に基づく保守的な分類。reference/tests変更はreference、reference/sfm_avle_ref変更はreference/比較/原本監査、Taviはreference/比較/parity、lexgen・lojban_taviはreference/比較、validationはreference/原本監査、target-useは独立job。README.md/CONTRIBUTING.mdのみの変更は分類器と最終判定。複数領域の変更は和集合。新しい依存関係を導入する際は同じPRで分類と回帰テストを更新する。
- 完全検証を週次・手動で再現できる。skipは新規artifactの存在を意味しない。比較実測・原本確定・証拠登録は別途必要。CI成功を認証や独立実証と混同しない。

従来の#100 CI（run 46868301042 / 46868301135 / 46868301253）は7実行job、合計408秒、最長157秒。変更範囲別の時間短縮は新CI測定後に報告する。実行時間とキュー時間・課金分数は別。全検証では選択・最終判定の追加コストが発生する。
