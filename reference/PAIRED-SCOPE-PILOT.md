# PAIR-SCOPE-STRUCTURE-PILOT/0.1.0（公開開発実測候補）

## 目的

#65・#45 の検討として、新しい量化・作用域の意味構造復元課題において旧 PAIR-COMP の全問正解という天井効果が残るかを小規模に観測する。#92 で固定した STRUCTURE 全96候補から、全16構造の base 表記を3言語で比較する。表記の選択は実測結果によらず base のみと事前固定する。alpha 不変性、世界条件付き推論、3×3 汎化は別実験とし、今回の成績からは主張しない。Tavi/Lojban の比較でもない。

| 項目 | 計画 |
|---|---|
| 対象 | ja/en/mini の制御断片、共通16意味構造 |
| 評価 | 述語・方向・量化順・外側否定の固定4二択 |
| 要求数 | 48（言語別16）、192判断相当 |
| 順序 | 構造ID昇順、言語順 en/mini/ja を構造ごとに循環 |
| モデル | 既存Decider無料版・固定provider・dated model echo・価格0・fallbackなし |
| 終了条件 | 48成功または初回契約・通信障害で停止、再試行なし |

言語ごとの全16構造は互いに異なる 4bit gold を持ち、各質問の周辺分布は8対8となる。表現に依存しない固定の選択ベクトルでは各言語 32/64 要素一致・全一致 1/16 となり、独立一様ランダム推測の期待値も要素 1/2・全一致 1/16 である。これは算術的基準であり、今回の実測で得た対照成績ではない。質問・世界・モデル等が異なる以前の表現なし実測とは因果比較しない。

完全実行時のみ、言語別の要素・完全一致、各質問の正答・tie・Brier、token、および4軸の最小対8組ずつの両端正解と期待変化を報告する。片方でも誤った対を識別成功と同一視しない。全48件が成功しない場合は `arms=null` とし、試行数・採点済み数・停止原因・原本のみを報告する。16構造の有限 census であり、独立した192観測とはみなさない。言語順・共通英語質問・既学習・語彙／説明資源等の交絡は残る。モデル echo は提供者の報告であって実重みの独立同定ではない。独立 holdout、一般言語優位、認証、CLQI への反映は行わない。

## 実行前の手続

1. 査読済みの clean な committed checkout を凍結し、実行版・モデル／endpoint・同意・無料枠・予算・停止方針を確認する。
2. リポジトリ外に新しい plan を生成する。生成元 commit、参照ソース digest、元 STRUCTURE 計画 digest、48件の完全 wire・gold・mapping・順序、および一意の正規絶対出力パスを保存する。登録には機密情報を含まない識別子と plan digest を使い、ローカルパスを含む plan 本体の公開は不要とする。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot prepare --study-id NEW-ID --registration-id NEW-REG --plan /private/new-plan.json --output /private/new-results

3. 表示された SHA-256 を結果取得前に Issue 等へ外部登録し、明示同意を別記録に残す。自己計算 digest は外部承認と同じではない。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot verify --plan /private/new-plan.json --pin REGISTERED_SHA256

4. 公開開発用の言語規則・表層・質問だけを既存の OpenRouter Decisions endpoint へ送る。gold や plan 全体は送信しない。実行には明示同意が必須である。実行条件は、報告された無料枠48以上、送信開始は同一 UTC 日（応答完了は翌日になり得る）、初回送信まで60秒以内、応答後10秒間隔、timeout 60秒、初回障害時の即時停止とする。価格上限0は実際の課金を独立に保証しない。実モデル版や利用可能性は実行時の別証拠に依存する。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot run --plan /private/new-plan.json --pin REGISTERED_SHA256 --output /private/new-results --ack-public-cloud

5. 固定 plan から検証済みの UTF-8 body をそのまま送信し、case ID・digest・時刻の attempt 記録と生応答の hex／hash を結合して保存する。出力先はリポジトリ外の登録済み正規絶対パスのみとし、quota 照会より前に排他的に新規ディレクトリを確保して、成功・失敗・中断後も削除しない。同一の plan/pin で別の出力先を指定しても拒否する。なお、この一回性は登録済みパスとその記録が同一ファイルシステム上で保持される範囲に限られる。複数端末での実行、記録削除、別 digest での再登録を技術的に完全防止するものではないため、独立登録簿で登録 ID を一意に管理し、再登録や結果ディレクトリ削除による再試行を禁止する。

   quota 照会の失敗や不足・期限切れは `preflight-failure.json`（`NOT-STARTED`）として区別し、`start.json` がないため開始済み試行の audit 対象外とする。予約直後の中断や記録障害では空ディレクトリになり得るほか、途中の source／時刻ガードによる中断は未完了原本となり `stop=null` になり得るが、いずれも再試行しない。応答内にキーの生バイト列または小文字 hex を検出した場合は原本を保存せず停止するものの、全エンコード形式や他の秘密情報の検出までは保証しないため、外部共有前には必ず秘密情報の有無を確認する。offline audit は登録済み保存先の原本再採点であり、実送信や請求額の独立証明ではない。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot audit --plan /private/new-plan.json --pin REGISTERED_SHA256 --output /private/new-results

本 PR は準備実装と mock 試験のみであり、現時点で事前登録、無料枠の新規照会、実 API 送信、独立確認用データの使用、実測結果はない。規範仕様・既存実測・既存評価契約は変更しない。
