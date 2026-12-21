# Tavi 頻度加重伝達費の合成評価器（#226）

本ドキュメントは、`research/tavi/freq_cost.py` の設計と検証範囲を整理した非規範の診断記録です。固定契約 JSON・SFM-AVLE 公式得点・既存ベースラインは変更しません。

## 1. 厳密有理数モデル（`fractions.Fraction`）

* **頻度加重期待費用**: `L = Σ p_i * E[c_i]`（確率分布の厳密和 `Σ p_i == 1` を検証）。
* **実効成功確率と正答伝達率**: `s_i = achieved ? (1 - error_prob_i^(max_retries + 1)) : 0`、`ok_i = s_i * (1 - misunderstand_prob_i)`。`overall_correct_rate`・`critical_correct_rate`・`low_freq_correct_rate` を集計します。
* **修復・失敗費用**: 有限回の再送（`max_retries`）と再送費用（`retry_cost`）を含み、未達成（未表現・過剰省略・無応答・再送上限超過）は分母から除外せず `budget_penalty` を課します。
* **併記指標**: 等頻度平均（`uniform_cost`）、低頻度層の**意図別期待費用**の加重 95% 点（`low_freq_expected_cost_p95`、実現値の分位点ではない）、重要稀少事象（`emergency`/`refusal`/`cancel`/`quantity`/`time`）の誤解率 `Σ p_i * s_i * P(misunderstand | accepted) / Σ p_i`。
* **公平比較と忠実度下限制約**: `rank_candidates_by_split` は全候補間で意図ごとの `(category, budget_penalty, max_retries)` 一致および共通の償却期間 `total_turns` を強制します（`overhead_by_candidate` は `(def_cost_D, sync_cost)` の 2 タプル）。`min_critical_correct_rate` / `min_low_freq_correct_rate` / `min_overall_correct_rate` を指定しない呼び出しは費用診断専用です。対象層（`critical` または `low_freq`）の確率質量が 0 で指標が `None` になる場合、対応する下限制約は空虚に満たされる扱いとします。
* **逆転・同点・不適格の分離**: `rank_reversed` は「`dev` で単独勝者かつ `eval` でも適格でありながら `eval` 最良値より厳密に悪化」した場合のみ `True` とし、同点（`tie_on_dev` / `tie_on_eval`）・`selected_worse_on_eval`・`selected_eval_ineligible` を区別して返します。

## 2. 未測定事項（明示）

* **実会話頻度未取得**: 多言語・複数地域の実会話データ（CEJC / Switchboard 等）に基づく実頻度分布、話者・会話単位の信頼区間、実音声の混同率は本モジュールの範囲外（未測定）です。
* 本モジュールは合成対照と感度分析専用であり、日常用途での優位性を主張する根拠ではありません。

## 3. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_freq_cost \
  research.tavi.test_typed_definitions -v
```
