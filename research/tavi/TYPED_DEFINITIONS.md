# Tavi 型付き動的概念定義と語彙状態同期（#245）

本ドキュメントは、`research/tavi/typed_definitions.py` の設計と検証範囲を整理した非規範の実装記録です。既存の `definitions.py`・`spoken.py`・`unified_context.py`・固定契約 JSON・SFM-AVLE 公式得点は変更しません。

## 1. 型付き非再帰定義と共通 IR

`typed_definitions.Session` は `semantic.Meaning` を共通 IR として、次の 4 種類の非再帰定義を扱います。

| カテゴリ | 型シグネチャ | 説明 |
|---|---|---|
| `entity` | `() -> entity` | 閉じた対象記述（`define_from_text` による表面形展開に対応） |
| `unary_predicate` | `(entity,) -> proposition` | 単項述語定義 |
| `binary_relation` | `(entity, entity) -> proposition` | 二項関係定義 |
| `function` | `(T1, ...) -> E/P/T/N` | 1 引数以上の関数定義 |

* **非再帰・上限**: 先行定義のみ展開可能とし、最大定義数 `MAX_DEFS = 64`・最大ノード数 `MAX_NODES = 256` を超過する場合は `ValueError` で拒否します。
* **変数捕獲防止**: 仮引数は `Meaning(kind, "param", (idx,))`、関係節の局所参照は `Meaning("entity", "gap", (idx,))` と演算子名を分離し、さらに呼び出し時の実引数に未束縛 `gap` が含まれる場合は拒否します。
* **既知合成と未知原子の区別**: 既知概念合成（`origin="composition"`）のみ登録でき、外部接地が必要な未知原子概念（`origin="new_atom"` 等）は `UnknownAtomError` で明示的に拒否します。

## 2. 語彙状態同期（音声・対話）

* `Session.state_digest()` は `session_id` と順序付き定義リスト（`def_id`・名前・型・`origin`・IR 本体）の正規 JSON に対する SHA-256 ダイジェストを返します。
* **音声チャネル**: `encode_synced_turn` / `decode_synced_turn` は `spoken.spell` / `spoken.hear` に `session_id#digest[:8]` を渡し、さらに `TypedTurnFrame` 上でフルダイジェストを照合します。欠落・不一致・順序違い・別セッション・改ざんフレームはすべて拒否されます。
* **対話接地**: `resolve_synced_turn` は話者・聴者の語彙状態一致を検証したうえで、`Frame("A", "B")` に基づき `i`/`you` を `participant` へ接地した共通 IR を返します。

## 3. 損益分岐モデル

`breakeven_report(def_cost_D, normal_len_L, ref_len_l, *, uses_n, sync_cost, repair_cost)` は次式を厳密整数で評価します。

`n * (L - l) > D + sync_cost + repair_cost`

## 4. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_typed_definitions \
  research.tavi.test_definitions \
  research.tavi.test_spoken \
  research.tavi.test_binding_oracle -v
```
