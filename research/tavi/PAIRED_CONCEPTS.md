# TAVI-PAIRED-CONCEPTS/0.1.0 — 二つの概念定義の組合せ

Refs #77 #97 #98。契約のみの先行commit fc4a334、実装前の算術訂正commit 2a43a54、固定blob 5b479a94fd459534f71f53ded48e1382481b6442。訂正はcrossの256個の8-token要求と32定義312 tokensの合計2360 tokens、288 messagesなので6792 bytesとするもの。母集団・gold・比較条件は変更なし。#136 merge c2802e6、PR CI 47142336816成功、両Python各323テスト、全5回帰。

親文法は一つの定義nuに限っていた。本候補は第二の名前muを追加し、di nu EXPR / di mu EXPRをそれぞれ一度だけ設置できる。両方の定義に暗黙の単項パラメータを置く。定義内のcallは禁止し、他の定義が既に設置されていても呼び出せない。設置失敗は状態を変更しない。pu/tuは相対参照、表層2束縛/64 tokens。呼出の展開は親のcapture-free absolute-level置換を用いる。語彙の追加はmuのみ。意味上の新規primitiveはない。

## 固定比較

既知のP/S/Rを持つ2個体256世界（Sは未使用）。内側の量化子×連言/選言×否定位置の16組で、R(x,y)を用いるD1とR(y,x)を用いるD2をペアにする。各ペアを独立セッションとする。同じ変数に適用するQx OP(D1(x),D2(x))の4要求でinlineとreuseを比較する。reuseは両定義の配布費を含む。別のセッションでcross Qx Qz OP(D1(a),D2(b))（a,bはx,zまたはz,x、両量化子とOP全組合せ）をreuseのみ検証する。crossをinline費用と比較しない。親の直接座標式goldと独立の明示レベルASTを用いる。

| 比較 | 要求数 | 真理値照合 | メッセージ | tokens | bytes |
|---|---:|---:|---:|---:|---:|
| same inline | 64 | 16,384 | 64 | 1,184 | 3,488 |
| same reuse | 64 | 16,384 | 96 | 760 | 2,184 |
| cross reuse | 256 | 65,536 | 288 | 2,360 | 6,792 |

上表は登録した期待値でありCI成功前の実績ではない。sameのbytes減少は約37.39%だが、message数は64→96と増える。外部frame費、共有語彙習得費、実行資源、誤り、実測は未評価なので一方が全軸で優越するとは主張しない。crossは深い展開を必要とするが任意のinline言語で表せないという主張はしない。5回帰で母集団、名前分離、原子的設置、禁止call、捕獲、引数順、兄弟scope、不正frame、契約変更を検証。

```sh
PYTHONPATH=reference:. python -B -m research.tavi.paired_concepts
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_paired_concepts.py -v
```

公開開発比較であり、独立holdout、音声、習得、一般的な語彙体系、再帰、規範変更、CLQI、認証の主張なし。ローカルPython未実行、CIと独立査読待ち。#102週次CI実イベント待ち、#95阻害維持。
