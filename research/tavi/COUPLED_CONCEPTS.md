# TAVI-COUPLED-CONCEPTS/0.1.0 — 相互依存する変数と概念再利用

Refs #77 #97 #98。先行契約のみのcommit 7fd618aa85555ed099de72abc6328cd24ab06fdc、blob 609dcbe8e328c402e89c7015986fa8824e27d6c1。PUBLIC-DEVELOPMENT-FORMAL-TEXT、認証効果なし。親#137 HEAD 41537e3、正式APPROVED、CI 47143867266成功（6成功・3意図的skip、両Python各328テスト、5回帰）、merge 5528895。親実験・採点・規格不変。

## 問題と設計

#137の異変数課題は、非空ドメイン上で各概念が別々の変数だけに依存するため、単純な連言/選言での分離が可能だった。査読ではその全65,536世界セルの分離等価性が確認された。登録prefix ASTの展開深さと意味上の最小表現深さは異なる。

本候補は元のcross課題の内側にR(x,z)を連言する。同一の16ペア・全量化子・演算子・引数順で256要求、256世界を固定する。

    Qx Qz (R(x,z) AND OP(D1(a), D2(b)))

D1、D2は親の既知のP/Rを用いる概念で、a,bはx,zまたはz,x。2個体のP/S/Rの世界表、S未使用。Rのbit位置は4+2*x+z。新しい意味primitiveは導入しない。

* inline: 定義・callなしのprefix文法に、最内側pu、一つ外側tu、二つ外側vuを採用する。最大3 active surface binders。
* reuse: #137のnu/mu定義とpu/tuをそのまま使う。各セッションで2定義を一度ずつ配布、表層最大2 active binders、展開内部最大3。変数捕獲を避けた絶対レベルASTへ正規化。

例: 定義 `di nu bi ko po pu ro tu pu`、`di mu bi ko po pu ro pu tu`、要求 `da ba bi ke ro tu pu ke nu tu mu pu`。同じASTのinline表現は `da ba bi ke ro tu pu ke bi ko po pu ro vu pu bi ko po pu ro pu tu`。

両方式のASTを独立の座標レベルgoldと一致させ、直接座標式で意味を照合する。比較は構造忠実度込みであり、任意の意味等価な短い式の探索ではない。

## 固定比較

以下は先行契約の期待値（最新CIでの成功確認前）。

| 方式 | 要求 | 世界セル | メッセージ | tokens | ASCII bytes | 表層最大束縛 |
|---|---:|---:|---:|---:|---:|---:|
| inline | 256 | 65,536 | 256 | 6,016 | 17,792 | 3 |
| reuse | 256 | 65,536 | 288 | 3,384 | 9,864 | 2 |

inlineは否定なし64要求×22 tokens、否定あり192要求×24 tokens。reuseは256要求×12 tokensと32定義312 tokens。全tokenは2文字、bytes=3*tokens-messages。定義配布費を含む削減率44.56%。メッセージ数は12.5%増える。共有語彙・規則・外部frameは既知で費用除外。追加参照語vuと定義機構の学習費、処理資源は未測定。全軸の優越を主張しない。

## 変数結合の実質

各要求・世界の量化前2×2行列について、真の位置集合が直積なら任意の単項Boolean関数の連言、偽の位置集合が直積なら選言に分離できる。空集合も直積とする。どちらでもない行列数を数える（量化子の異なる要求が同じ行列を持つ場合も登録request-world単位で数える）。またR制約を外した元の式との差、異なる閉式truth vector数を別報告する。

明示反例: P(0)=P(1)=true、Rは対角のみtrue、D1,D2は存在・選言・否定なし。概念は両個体でtrue、結合後行列は[[1,0],[0,1]]、結合前は全true。前者は任意の2単項Boolean関数の連言にも選言にも分解できない。全称×全称では真理値も異なる。これは量化前の限定分離不能性であり、閉式の全意味等価表現についての長さ下界ではない。

5回帰: 全131,072真理値照合と費用、全16 Boolean行列について任意の単項関数の独立全列挙との分類一致、明示反例、3段階束縛とscope終了・不正文、契約変更。

```sh
PYTHONPATH=reference:. python -B -m research.tavi.coupled_concepts
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_coupled_concepts.py -v
```

公開開発用の限定形式比較。独立holdout、音声・人間・AIの実測、誤り率、推論資源、一般的最適性は未測定。ローカルPython未実行、CI・独立査読待ち。#102実schedule待ち、#95阻害維持、実験承認0。
