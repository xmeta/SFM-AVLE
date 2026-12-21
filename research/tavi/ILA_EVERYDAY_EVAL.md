# IL-A 日常の基本表現・対話達成度 試作評価器（#225）

本ドキュメントは、`research/tavi/ila_everyday_eval.py` の設計と検証範囲を整理した非規範の試作記録です。現行の認証条件・固定契約 JSON・SFM-AVLE 公式得点・既存ベースラインは変更しません。

## 1. 評価対象と既存指標との非重複対応

* **対象**: 人間向け IL-A および日常対話を用途に掲げる人間–AI 条件（機械検証専用 AV-M には強制しない）。
* **非重複の整理**:
  * **基本表現 `B` / 対話達成度 `D`** は、C1・C5・D1・H2 と同じ観測を重複加点しない独立パネルとして集計します。
  * `#228`（`3.10.0-draft.2 §24.3.3–5` の試行台帳要件）および `#231`（16 条件の台本対話）と区別し、本モジュールの合成フィクスチャは HH / S-HH の観測には算入しません。

## 2. 暫定 8 領域・厳密集約・不変条件

* **暫定 8 領域**: `people_relationships`（人と関係）、`food_health`（食事・体調）、`location_movement`（位置・移動）、`time_schedule`（時刻・予定）、`shopping_quantity`（買物・数量）、`home_work`（家庭・仕事）、`emotion_smalltalk`（気持ち・雑談）、`help_safety`（助け・危険回避）。
* **発話行為**: `question`・`request`・`refusal`・`agreement`・`apology`・`thanks`・`conjecture`・`correction`。
* **厳密有理数集計（`fractions.Fraction`）**:
  * `B` は `expected_basic_ids` 指定・全 8 領域に有効分母・`unmeasured_basic_count == 0` のときのみ算出します。`D` も同様に `expected_dialogue_ids` 指定・全 8 領域に有効分母・`unmeasured_dialogue_count == 0` のときのみ算出します。
  * `panel_complete=True` は上記 `B` / `D` 両方が算出可能（かつ `fixed_panel_verified=True`）な場合のみ成立し、統合点 `100√(B×D)` もその場合のみ返します。固定パネル ID 未指定または不完全パネルでは診断用の領域別値・件数・測定率（`*_measurement_rate`）のみ返します。
  * `item_id` / `dialogue_id` の重複は常に拒否します。`critical_misunderstanding=True` は修復されなかった最終的な重大誤解と定義し、`succeeded=False`（および `first_try_success` / `post_repair_success` 禁止）を強制します。
  * 発話不要で成功する対照（`requires_communication=False`）は `D` 分母から除外します。
* **チャネル・主体・分割の厳密分離**: `channel`（`text` / `speech`）、`actor`（`human` / `machine`）、`source_split`（`dev` / `eval`）の混在は `ValueError` で拒否します。
* **成功フラグの不変条件**:
  * `status != "measured"`（`unmeasured` / `unexpressible`）では `first_try_success`・`post_repair_success`（および対話の `goal_achieved`）を `False` に強制します。
  * `first_try_success` / `post_repair_success` は最終成功（`succeeded=True`、対話では `1 <= turns_used <= turn_budget` かつ `total_utterance_units > 0`）を必須とします。
  * `total_utterance_units > 0` の対話は `turns_used >= 1` を必須とします。
* **専用語・合成表現・定型句**: `expression_kind`（`dedicated` / `compositional`）ごとに件数と平均発話量を別記します。`canned` は形式だけで機械的に不合格とせず、意味忠実かつ `generalization_passed=True` なら許容し、一般化失敗（`generalization_passed=False`）と区別します。

## 3. 集計器負対照（合成ラベル注入テスト）

`run_discriminative_controls()` は、事前に失敗ラベルを与えた合成観測 5 件を集計器が不合格扱いできるかを検証する単体テストです。実発話から暗記や常時同意を自動検出する実証ではなく、独立した観測生成は後続課題です。

1. 短いが必須情報を欠く断片（`short_unexpressive_fragment_rejected`）
2. 定型句の一般化失敗（`canned_generalization_failure_rejected`）
3. 常時同意（`always_agree_rejected`）
4. 無通信・無応答（`zero_communication_silence_rejected`）
5. 拒否・取消・訂正後の旧状態実行（`stale_state_after_refusal_or_correction_rejected`）

## 4. 未測定事項（明示）

* 多言語・文化背景にまたがる人間同士（文字・音声別）の試験、判定者間一致（IAA）、参加者・場面単位の不確実性区間、重み感度・認証閾値の校正、および生発話からの独立した観測生成は未測定です。

## 5. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_ila_everyday_eval -v
```
