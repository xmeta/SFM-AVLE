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

* **再帰的 IR 検証**: `define` および `call` の実引数は、`semantic.RULES` / `unified.WORDS` 由来の演算子登録表に対して演算子・項数・子ノードの型・束縛を再帰的に検証します（未登録概念 `unknown_concept` や不正な子型は `origin="composition"` でも拒否します）。
* **厳密タプル不変条件**: 全ノードで `Meaning.args` が厳密に `tuple` であることを要求し（`list` 等の可変シーケンスは拒否）、登録時・呼び出し時に深いコピー（`_freeze_ir`）を行うことで登録後の IR 改ざんとダイジェスト変動を防ぎます。
* **`number` 演算子の範囲**: 現時点の `_OP_SIGNATURES` は `integer` リテラルと `semantic.RULES` 由来の演算子に対応しており、`semantic._number` が生成する算術・比較演算子（`+`, `-`, `*`, `/`, `size` 等）は範囲外として明示的に拒否します。
* **非再帰・上限**: 先行定義のみ展開可能とし、最大定義数 `MAX_DEFS = 64`・最大ノード数 `MAX_NODES = 256` を超過する場合は `ValueError` で拒否します。
* **変数捕獲防止**: 仮引数は `Meaning(kind, "param", (idx,))`、関係節の局所参照は `Meaning("entity", "gap", (idx,))` と演算子名を分離し、さらに呼び出し時の実引数に未束縛 `param` または `gap` が含まれる場合は拒否します。
* **既知合成と未知原子の区別**: 既知概念合成（`origin="composition"`）のみ登録でき、外部接地が必要な未知原子概念（`origin="new_atom"` 等）は `UnknownAtomError` で明示的に拒否します。

## 2. 語彙状態同期（音声・対話）

* **表面形を含む不変定義とダイジェスト**: `Definition.surface`（`entity` 定義の正規 Unified 表面形、任意）を不変レコード・`snapshot`・`state_digest`・`sync_from` の対象に含め、`define` 時に `analyze("va " + surface) == body` を検証します。これにより、同期後の受信側でも双方向の `expand_text` が一貫して動作します。
* **原子的な同期反映**: `sync_from` は一時的な `Session` ステージング領域で全定義を検証し、すべて成功した場合のみ内部状態を一括置換します。後続エントリに不備（重複名等）がある場合は先行エントリも一切残りません。
* **音声チャネル**: `encode_synced_turn` / `decode_synced_turn` は `spoken.spell` / `spoken.hear` に `session_id#digest[:8]` を渡し、さらに `TypedTurnFrame` 上でフルダイジェストを照合します。欠落・不一致・順序違い・別セッション・改ざんフレームはすべて拒否されます。
* **対話接地**: `resolve_synced_turn` は話者・聴者の語彙状態一致を検証したうえで、`Frame("A", "B")` に基づき `i`/`you` を `participant` へ接地した共通 IR を返します。

## 3. 損益分岐モデル（算術モデル）

`breakeven_report(def_cost_D, normal_len_L, ref_len_l, *, uses_n, sync_cost, repair_cost)` は仮定パラメータに対して次式を厳密整数で評価します。

`n * (L - l) > D + sync_cost + repair_cost`

※ 現在の音声経路（`encode_synced_turn`）は参照を完全展開してから送信するため、本関数は実通信の圧縮実証ではなく算術モデルです。独立盲検セットによる圧縮効果の実測は後続課題として分離しています。

## 4. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_typed_definitions \
  research.tavi.test_definitions \
  research.tavi.test_spoken \
  research.tavi.test_binding_oracle -v
```
