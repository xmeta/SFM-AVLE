# CI実行方針

#102 への対応として、変更範囲に応じて必要な検証スイートを選択し、同一 PR における古い実行の重複を停止する。既存の試験内容・認証・規範仕様は変更しない。

- **PR**: merge commit の base／head 親を照合し、base と実際の checkout の差分を NUL 区切りで取得する。rename は旧パス・新パスの両方を判定対象とし、削除も含める。GitHub の changed-files API の件数制限には依存しない。
- **`main` push**: before／after の差分で統合結果を検証する。shallow checkout 等で before が得られない場合は全検証へフォールバックする。`main` の異なる push 同士はキャンセルしない。
- **手動・週次・重複停止**: 手動の `workflow_dispatch` および週次スケジュール（UTC 日曜 18:23）では全検証を実行する。通常ブランチへの push 単独では起動せず、PR では最新の run のみを残す。PR から `main` への統合後の再検証は意図的に維持する。
- **全検証へのフォールバック**: CI 設定、仕様、校正／fixture／共有入力、未知パス、および差分取得失敗や親コミット不一致の場合は全検証を選択する。分類器の単体テストが失敗した場合は CI 全体を失敗とする。
- **最終判定（`validation-result`）**: スイートごとの選択・成功・skip を `validation-result` で明示的に区別し、必要な job の失敗・cancel・予期しない skip を成功扱いしない。将来 branch protection を設定する場合はこの最終 job を必須チェック候補とする（本変更では保護設定を変更しない）。
- **各スイートの実行内容**: `reference`（Python 3.11／3.12、構成妥当性・全 scope 計画・artifact 等）、比較、過去原本監査、`parity` は従来と同じ手順を維持する。`target-use` は独立 job 内で両 Python バージョンを実行し、生成結果の一致も確認する。`archive`／`parity` は `workflow_call` 化し、単独トリガーを廃止する。
- **保守的なパス分類**: 現在の依存関係に基づき、`reference/tests` の変更は `reference`、`reference/sfm_avle_ref` の変更は `reference`／比較／原本監査、Tavi は `reference`／比較／`parity`、`lexgen`・`lojban_tavi` は `reference`／比較、`validation` は `reference`／原本監査、`target-use` は独立 job を選択する。`README.md`／`CONTRIBUTING.md` のみの変更は分類器と最終判定のみを実行する。複数領域の変更は和集合とし、新しい依存関係を導入する際は同じ PR で分類規則と回帰テストを更新する。
- **独立スクリプト**: `research/lojban_tavi/world_axis_coverage.py` は単独で完結するため、上記のディレクトリ分類から除外する。毎回 changes で Python 隔離モードで直接検算する。失敗・15秒超過・削除時は失敗する。削除・改名・他処理からの参照追加時は同じPRで STANDALONE とテストを更新する。混在差分は他のパスの検証を維持する。
- **再現性と境界**: 完全検証は週次・手動でいつでも再現できる。skip は新規 artifact の存在を意味しない。比較実測・原本確定・証拠登録は別途必要であり、CI の成功を認証や独立実証と混同してはならない。

従来の #100 CI（run `46868301042` / `46868301135` / `46868301253`）は 7 実行 job、合計 408 秒、最長 157 秒であった。変更範囲別の時間短縮効果は新 CI の実測後に報告する。実行時間とキュー時間・課金分数は区別して扱い、全検証時は選択・最終判定の追加コストが発生する点も考慮する。
