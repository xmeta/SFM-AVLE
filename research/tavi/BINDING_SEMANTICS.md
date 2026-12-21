# Tavi Unified 変数束縛の一般化と有限世界意味論（#244）

本ドキュメントは、`research/tavi/unified.py` の相対節（`ri`）における変数束縛制約の解消と、独立有限世界オラクル（`research/tavi/binding_oracle.py`）の評価範囲を整理した非規範の実装記録です。既存仕様および SFM-AVLE 公式得点は変更しません。

## 1. 変更点：`ri` における複数局所参照の許可

従来、`unified.py` は `parts[1][1].count(0) != 1` により、関係節 `ri` 内の局所 `gap`（`re` = 0）をちょうど 1 回に制限していました。そのため、`semantic.py` の De Bruijn 相対番号で一意に解釈可能な次の表現まで構文段階で拒否していました。

* **複数参照**（`#244` 反例）: `va ri pana me mafu mi re sira tu re`（私が会い、かつあなたが知っている人）
* **自己関係**: `va ri pana miru re re`（自分自身を見ている人）
* **内外変数の同時参照**: `va ri pana me mafu mi re mafu re ri pana me miru ru re re sira re ru re`（外側 `ru re` = 1 と内側 `re` = 0 の同時使用）

本変更では `parts[1][1].count(0) < 1` へ緩和し、**0 回の空虚な関係節**・**未束縛参照**・**`da`/`di` 修飾子内での変数捕獲**は引き続き拒否します。また、`va ri buka me re re` のように構文上は複数 `gap` として通っても `me` の型要求（`P, P`）を満たさない式は `semantic.analyze` が拒否します。

## 2. 有限世界オラクル（`binding_oracle.py`）の評価範囲

| 区分 | 対象 | 扱い |
|---|---|---|
| **評価対応** | 有限非空個体集合、定数（`i`/`you`）、単項・二項述語、命題定数 | `FiniteWorld` 内で明示定義されたもののみ評価 |
| **評価対応** | `relative`（任意深さの De Bruijn `env`）、`da`/`di` 展開（`designed_for`/`contains`） | `ri` の明示表現と同一の結果を返す |
| **評価対応** | `not` / `and` / `but` / `or`、`assert` / `question` | 厳密な Boolean 評価 |
| **明示的拒否（範囲外）** | 様相（`fo` 等）、時間・相、依頼・感謝等の語用発話行為、未登録述語 | 暗黙に偽へ補完せず `ValueError` を送出 |

* **事前全体検証**: `evaluate_node` は評価前に `validate_node` で意味木全体を走査するため、短絡評価（`False AND 未登録述語` / `True OR 未対応様相`）や空候補の `relative` 本体であっても明示的に `ValueError` で拒否します。
* **世界の不変性と名前空間**: `FiniteWorld` は構築時に外延が `entities` / `entities × entities` に属すること・`props` が厳密な `bool` であること・`constants` と `unary` で同一名が衝突しないことを検証し、内部辞書を `MappingProxyType` と `frozenset` で凍結します。また、`evaluate_node` は評価前に `env` が `tuple` であり全要素が `world.entities` に属することを検証します。単一の有限世界テストの一致は、その世界での動作確認であり、全世界での一般的な意味同値の証明ではありません。

## 3. 検証方法

```sh
PYTHONPATH=reference:. python3 -B -m unittest \
  research.tavi.test_unified \
  research.tavi.test_semantic \
  research.tavi.test_binding_oracle -v
```
