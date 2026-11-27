# PAIR-COMP-CHOICE-PILOT/1.0.0

研究用の初回選択型予備実験。#60修正版に依存。既存96件のうち固定12 ID（000,015,017,030,034,045,051,060,068,075,085,090）を各言語に使用する。各16 IDブロック2件の決定論的部分集合で、無作為標本でも全96件の代表性を保証するものでもない。部分集合の定数option_0基準は各言語40/96要素正解（5/12）、全一致0/12。モデルを呼ぶ表現なし対照ではない。項目ごとen/mini/jaを循環回転し言語の位置を均衡化。1回8質問・36リクエスト/288質問、10秒以上の応答後間隔、HTTPソケットtimeout60秒、同一UTC日、再試行なし、初回障害停止。接続/読み取り時間の厳密な全体deadlineではない。初回直前に既存無料枠GETで36以上確認し、最初のPOST直前に60秒/UTC日を再検査。quotaは予約・課金保証ではなくDecisionsの計数も未確認。固定free model/provider/max_price・応答zero cost/is_byokの検査を維持。価格制約が提供側で実際に強制されることの独立証明ではない。

```sh
PYTHONPATH=reference python -B -m sfm_avle_ref.choice_pilot prepare --study-id NEW-ID --preregistration-id NEW-REGISTRATION --plan /path/to/plan.json
PYTHONPATH=reference python -B -m sfm_avle_ref.choice_pilot verify --plan /path/to/plan.json --pin REGISTERED_SHA256
# 実行は独立査読後、外部登録・公開開発用コーパス送信同意を得てからのみ
PYTHONPATH=reference python -B -m sfm_avle_ref.choice_pilot run --plan /path/to/plan.json --pin REGISTERED_SHA256 --output /path/to/new-results --ack-public-cloud
PYTHONPATH=reference python -B -m sfm_avle_ref.choice_pilot summarize --plan /path/to/plan.json --pin REGISTERED_SHA256 --output /path/to/new-results
```

prepareは元参照commit/source digest・固定コーパスpin・実送信bytesのhash列を生成。run/verify/replayは再構築と外部pinを要求。送信経路は凍結コーパスからのみ構築し任意surface/候補/gold入力なし。既存実験の原本・得点は変更しない。別ディレクトリで新規実行することを技術的に禁止する仕組みではないが、同じstudyを再実行して成功結果だけ選択しない。結果dirは新規作成のみ、開始・各attempt・各observationをatomic no-clobberで保存、HTTP status、保持応答hex/len/hash、派生scoreを記録。秘密の完全一致/hex検査は包括的でない。障害時に全原本が取得できる保証はない（通信/フレーミング/秘密検出時は本文なし）。attemptはTLS接続前のmarkerであり、実POST直前の時刻や送信成立を保証しない。無料枠照会で例外・不足・時刻不整合が起きた場合、予約済み結果dirは空のまま残り、start.jsonがないため未開始・監査不能。CLIはHTTPExceptionも秘匿した失敗表示とexit2に変換し、同じdirへの再試行を拒否する。未完了・途中例外・プロセス中断ではsummaryがない場合がある。オフライン再検証は捕捉したbytes・元judge・score・順序・時刻・summaryの照合であり、独立実行真正性を保証しない。

完全なarmのみ率/Brierを表示、不完全armは観測件数・観測分token合計のみ、全36件契約成功時のみ対応表。tieは不正解（未確定）で確率自体のBrierは保持、応答契約障害は得点化せず停止。部分集合の比較は記述的で言語等価、母集団推論、正式C1/C3/CVL/認証ではない。log lossやECEは別途定義・登録する。今回は合成試験のみで実API呼出なし。
