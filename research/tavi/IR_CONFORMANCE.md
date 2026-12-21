# Tavi 型付き共通 IR 適合検査と層分離（#239 追補）

本ドキュメントは、`#239` の 2026-12-21 再査読追補に対応する非規範の検証記録です。既存の `semantic.py`・固定契約 JSON・SFM-AVLE 公式得点は変更しません。

## 1. 埋め込み形式の分類（`unified.TAGS` 全 14 種）

| 区分 | タグ / 演算子 | `#244` / `#245` 共通 IR での扱い |
|---|---|---|
| **共通 IR 降格済み** | `physical` / `compact` / `checked16` / `checked40`（`physical8`）、`number`、`name`、`loan`、`scope`、`join`、`context` | 型付き `Meaning` ノードとして検証 |
| **不透明な旧形式（未降格）** | `binding`（`xi`）、`chain`（`xe`）、`refer`（`ze`）、`daily`（`zu`） | 復号値と固有の型を保持したまま、`#244` オラクルおよび `#245` 型付き定義からは明示的に拒否（`out_of_scope` / `ValueError`） |

## 2. 3 層の厳密分離（`ir_conformance.inspect_layers`）

1. **型・展開エラー（`type_error`）**: `typed_definitions.Session.expand_text` および `semantic.analyze` によるハード拒否。
2. **選択制限の助言（`selection_warnings`）**: `semantic.selection_warnings` による非拒否の助言。有効な型を持つ文は警告があっても拒否しません。
3. **有限世界評価（`world_status` / `world_value` / `world_reason`）**: 任意の `FiniteWorld` を明示指定した場合のみ `#244` の `binding_oracle.evaluate_node` を実行し、不透明な旧形式や様相演算子等は型エラーと混同せず `out_of_scope` として返します。

## 3. `#244`・`#245` との接続と未対応事項

* `#245` の `Session.define_from_text` で定義した表現を `inspect_layers(..., session=..., world=...)` で展開・型検査・有限世界評価まで一貫して検証しています。
* **範囲外（明示）**: 人間・AI による独立盲検評価と未知原子概念の理解は `#225`・`#31`・`#77` の担当とし、本モジュールの機械検査には含めません。

## 4. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_ir_conformance \
  research.tavi.test_semantic \
  research.tavi.test_binding_oracle \
  research.tavi.test_typed_definitions \
  research.tavi.test_unified \
  research.tavi.test_unified_context -v
```
