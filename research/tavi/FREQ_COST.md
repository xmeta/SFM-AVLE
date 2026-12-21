# Tavi 頻度加重伝達費の合成評価器（#226）

本ドキュメントは、`research/tavi/freq_cost.py` の設計と検証範囲を整理した非規範の診断記録です。固定契約 JSON・SFM-AVLE 公式得点・既存ベースラインは変更しません。

## 1. 厳密有理数モデル（`fractions.Fraction`）

* **頻度加重期待費用**: `L = Σ p_i * E[c_i]`（確率分布の厳密和 `Σ p_i == 1` を検証）。
* **修復・失敗費用**: 有限回の再送（`max_retries`）と再送費用（`retry_cost`）を含み、未達成（未表現・過剰省略・無応答・再送上限超過）は分母から除外せず `budget_penalty` を課します。
* **併記指標**: 等頻度平均（`uniform_cost`）、低頻度層の達成率と p95 費用、重要稀少事象（`emergency`/`refusal`/`cancel`/`quantity`/`time`）の条件付き誤解率。
* **`#245` 動的定義との接続**: `def_cost_D` と `sync_cost` を `total_turns` で償却加算でき、`typed_definitions.breakeven_report` の純節約量 `n * (L - l) - (D + sync_cost)` と厳密一致します。
* **開発／評価分離**: `rank_candidates_by_split` で開発頻度（`dev_probs`）による選定と保留評価頻度（`eval_probs`）での順位逆転を検出します。

## 2. 未測定事項（明示）

* **実会話頻度未取得**: 多言語・複数地域の実会話データ（CEJC / Switchboard 等）に基づく実頻度分布、話者・会話単位の信頼区間、実音声の混同率は本モジュールの範囲外（未測定）です。
* 本モジュールは合成対照と感度分析専用であり、日常用途での優位性を主張する根拠ではありません。

## 3. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_freq_cost \
  research.tavi.test_typed_definitions -v
```
