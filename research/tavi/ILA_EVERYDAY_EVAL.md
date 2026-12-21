# IL-A 日常の基本表現・対話達成度 試作評価器（#225）

本ドキュメントは、`research/tavi/ila_everyday_eval.py` の設計と検証範囲を整理した非規範の試作記録です。現行の認証条件・固定契約 JSON・SFM-AVLE 公式得点・既存ベースラインは変更しません。

## 1. 評価対象と既存指標との非重複対応

* **対象**: 人間向け IL-A および日常対話を用途に掲げる人間–AI 条件（機械検証専用 AV-M には強制しない）。
* **非重複の整理**:
  * **基本表現 `B` / 対話達成度 `D`** は、C1・C5・D1・H2 と同じ観測を重複加点しない独立パネルとして集計します。
  * `#228`（`3.10.0-draft.2 §24.3.3–5` の試行台帳要件）および `#231`（16 条件の台本対話）と区別し、本モジュールの合成フィクスチャは HH / S-HH の観測には算入しません。

## 2. 暫定 8 領域・厳密集約・分離規則

* **暫定 8 領域**: `people_relationships`（人と関係）、`food_health`（食事・体調）、`location_movement`（位置・移動）、`time_schedule`（時刻・予定）、`shopping_quantity`（買物・数量）、`home_work`（家庭・仕事）、`emotion_smalltalk`（気持ち・雑談）、`help_safety`（助け・危険回避）。
* **発話行為**: `question`・`request`・`refusal`・`agreement`・`apology`・`thanks`・`conjecture`・`correction`。
* **厳密有理数集計（`fractions.Fraction`）**:
  * `B` = 8 領域すべてに有効分母がある場合の領域内成功率の等重み平均（1 領域でも欠ける場合は `None`）。
  * `D` = 8 領域すべてに有効分母がある場合の領域内成功率の等重み平均（発話不要で成功する対照 `requires_communication=False` は分母から除外）。
  * 統合試案 = `100√(B×D)`（`B` または `D` が `None` の場合は未算出 `None`）。
  * 併記指標: `basic_domain_min`、`dialogue_domain_min`、`critical_misunderstanding_rate`、`first_try_success_rate`、`post_repair_success_rate`、`avg_turn_count`、`total_speaking_seconds`、`max_shared_lexicon_cost`、`max_training_seconds`。
* **未測定と表現不能の分離**: `status="unmeasured"` は分母から除外して件数記録し、`status="unexpressible"` は失敗として分母に残します。
* **チャネル・主体の厳密分離**: `channel`（`text` / `speech`）および `actor`（`human` / `machine`）が混在した入力は `ValueError` で拒否します。
* **専用語 vs 合成表現**: `expression_kind`（`dedicated` / `compositional`）ごとに件数と平均発話量を別記します。
* **初回成功の正発話量制約**: `first_try_success=True` には `utterance_units > 0`（または `total_utterance_units > 0`）を必須とします。

## 3. 識別力検証の負対照（5 種）

`run_discriminative_controls()` により以下 5 条件をすべて不合格として識別します。

1. 短いが必須情報を欠く断片（`short_unexpressive_fragment_rejected`）
2. 定型句暗記（`memorized_canned_phrase_rejected`）
3. 常時同意（`always_agree_rejected`）
4. 無通信・無応答（`zero_communication_silence_rejected`）
5. 拒否・取消・訂正後の旧状態実行（`stale_state_after_refusal_or_correction_rejected`）

## 4. 未測定事項（明示）

* 多言語・文化背景にまたがる人間同士（文字・音声別）の試験、判定者間一致（IAA）、参加者・場面単位の不確実性区間、重み感度・認証閾値の校正は未測定です。

## 5. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_ila_everyday_eval -v
```
