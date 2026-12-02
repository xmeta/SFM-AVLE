# PAIR-SCOPE-STRUCTURE-PILOT/0.1.0（公開開発実測候補）

## 目的

#65/#45：新しい量化・作用域の意味構造復元課題で、旧PAIR-COMPの全正解という天井効果が残るかを小規模に観測する。#92で固定したSTRUCTURE全96候補から、全16構造のbase表記を3言語で比較する。表記の選択は実測結果によらずbaseのみと事前固定する。alpha不変性、世界条件付き推論、3×3汎化は別実験とし、今回の成績から主張しない。Tavi/Lojbanの比較でもない。

| 項目 | 計画 |
|---|---|
| 対象 | ja/en/mini の制御断片、共通16意味構造 |
| 評価 | 述語・方向・量化順・外側否定の固定4二択 |
| 要求数 | 48（言語別16）、192判断相当 |
| 順序 | 構造ID昇順、言語順 en/mini/ja を構造ごとに循環 |
| モデル | 既存Decider無料版・固定provider・dated model echo・価格0・fallbackなし |
| 終了条件 | 48成功または初回契約・通信障害で停止、再試行なし |

言語ごとの全16構造が異なる4bit goldを持ち、各質問の周辺は8対8。表現に依存しない同一の一意選択ベクトルは各言語32/64要素、全一致1/16。独立一様ランダム推測の期待値も要素1/2・全一致1/16。これは算術的基準であり、今回の実測で得た対照成績ではない。質問・世界・モデル等が異なる以前の表現なし実測とは因果比較しない。

完全実行時のみ言語別の要素・完全一致、各質問の正答・tie・Brier、token、4軸の最小対8組ずつの両端正解と期待変化を報告する。片方でも誤った対を識別成功と同一視しない。全48件が成功しない場合はarms=null、試行数・採点済み数・停止原因・原本のみを報告。16構造の有限censusであり独立した192観測とはみなさない。言語順・共通英語質問・既学習・語彙/説明資源等の交絡は残る。モデルechoは提供者の報告であって実重みの独立同定ではない。独立holdout、一般言語優位、認証、CLQIへの反映なし。

## 実行前の手続

1. 査読済みのclean committed checkoutを凍結し、実行版・モデル/endpoint・同意・無料枠・予算・停止方針を確認する。
2. リポジトリ外に新しいplanを生成する。生成元commit、参照ソースdigest、元STRUCTURE計画digest、48件の完全wire・gold・mapping・順序および一意の正規絶対出力パスを保存する。登録には機密情報を含まない識別子とplan digestを使い、ローカルパスを含むplan本体の公開は不要。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot prepare --study-id NEW-ID --registration-id NEW-REG --plan /private/new-plan.json --output /private/new-results

3. 表示されたSHA-256を結果取得前にIssue等へ外部登録し、明示同意を別記録に残す。自己計算digestは外部承認と同じではない。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot verify --plan /private/new-plan.json --pin REGISTERED_SHA256

4. 公開開発用言語規則・表層・質問だけを既存のOpenRouter Decisions endpointへ送る。goldやplan全体は送信しない。実行には明示同意が必須。報告された無料枠48以上、送信開始は同一UTC日（応答完了は翌日となり得る）、最初の送信まで60秒、応答後10秒間隔、timeout60秒、最初の障害で停止。価格上限0は実際の課金を独立に保証しない。実モデル版/利用可能性は実行時の別証拠に依存する。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot run --plan /private/new-plan.json --pin REGISTERED_SHA256 --output /private/new-results --ack-public-cloud

5. 固定planから検証済みUTF-8 bodyをそのまま送信し、case ID・digest・時刻のattemptと生応答hex/hashを結合。出力先は登録済みの正規絶対パスのみ、リポジトリ外。quota照会より前に排他的に新規ディレクトリを確保し、成功・失敗・中断後も削除しない。同一plan/pinで別の出力先を指定しても拒否する。この一回性は登録済みパスとその記録が同一ファイルシステムで保持される範囲に限る。複数端末、記録削除、別digestの再登録を技術的に完全防止しないため、独立登録簿で登録IDを一意に管理し、再登録・結果dir削除による再試行を禁止する。quota照会失敗・不足/期限切れはpreflight-failure.json（NOT-STARTED）として区別し、start.jsonがないため開始済み試行のaudit対象外。予約直後の中断や記録障害は空dirになり得る。途中のsource/時刻guardによる中断は未完了原本でありstop=nullとなり得る。いずれも再試行しない。応答内のキーの生バイト列または小文字hexを検出した場合は原本を保存せず停止するが、全エンコードや他の秘密情報の検出は保証しない。外部共有前には秘密情報を確認する。offline auditは登録済み保存先の原本再採点であり送信/請求の独立証明ではない。

    PYTHONPATH=reference python -B -m sfm_avle_ref.paired_scope_pilot audit --plan /private/new-plan.json --pin REGISTERED_SHA256 --output /private/new-results

本PRは準備実装とmock試験のみ。現時点で事前登録、無料枠の新規照会、実API送信、独立確認用データの使用、実測結果はない。規範仕様・既存実測・既存評価契約を変更しない。
