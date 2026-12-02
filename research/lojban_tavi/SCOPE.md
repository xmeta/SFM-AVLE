# ロジバンとTaviの型付き作用域比較（研究用）

#77 第4基準の部分実装。公開済み #65 の16意味と #79 のTaviを再利用する。初期登録 ad5e6d6、実行前音節誤記訂正 9935cc9（poi の oi は二重母音）、最終固定契約 blob 065bc334293ed6a7f0120b06b612720203a0dd72。盲検評価ではない。

## 登録表現

CLL [16.5](https://lojban.org/publications/cll.before-20160614/cll_v1.1_xhtml-section-chunks/section-prenex-elision.html) の前置量化節と限定関係節、[16.9](https://lojban.org/publications/cll.before-20160606/cll_v1.1_xhtml-section-chunks/section-negation-boundaries.html) の前置否定を採用する。ko'a/ko'e は事前に領域A/Bを表す集合に対応づける。cmima は集合の成員関係、viska/sidju は x1/x2 の観測関係（[語彙資料](https://mw.lojban.org/papri/Simple_gismu)）。他の引数は実験世界で固定する。

- `ro da poi ke'a cmima ko'a ku'o su'o de poi ke'a cmima ko'e ku'o zo'u da viska de`：Aの各成員がBの少なくとも一人を見る。
- `su'o de poi ke'a cmima ko'e ku'o ro da poi ke'a cmima ko'a ku'o zo'u da viska de`：Aの全成員が見るBの成員が存在する。
- 前置の `na ku` は全体否定。引数順を交換すれば関係方向が変わる。登録変数 da/de/di の異なる2名を許容し、領域でα正規化する。

固定パーサーのHTML/Wasmハッシュを検証し、入力の完全消費、ASTの非切断、全非空白バイトのAST葉による被覆を要求する。AST葉から取得した終端語列を単一ASCII空白で再連結し、元の入力と完全一致することを要求してから限定文法に照合して復号する。AST葉が隣接するcmavoを別々に返しても空白省略を登録表現として受理しない。完全なロジバンAST意味変換器ではない。登録外の表現の拒否はロジバン全体の文法違反を意味しない。

## 評価

16意味×6名前対×16世界＝1,536セル。Taviとの直接比較は各候補の正準断定16文×16世界＝256セルに限定する。質問はロジバン側未測定。復元した意味構造を実際の関係表で再帰評価し、親オラクルに照合する。四つの意味変更は各256セルを検査し、実際に真理値が変わった件数を別集計する。登録外対照は13件（従来の10件に roda、su'ode、naku の空白省略3件を追加）。この3件はロジバン全体の構文違反ではなく登録契約違反の対照である。正準断定16件の設計上の費用はロジバン480音節・1,328 ASCIIバイト、Tavi168音節・488 ASCIIバイト。両候補の合計を回帰テストで固定する。修正後の再実行はCIで確認する。語彙・文法全体にわたる最適性や音声性能を主張しない。導入・学習・参加者実験、LVL接続、新規述語は未完了。

```sh
PYTHONPATH=reference:. python -B -m unittest research.lojban_tavi.test_scope_compare -v
PYTHONPATH=reference:. python -B -m research.lojban_tavi.scope_compare /tmp/lojban-playground.html
```

固定パーサーの取得は既存比較と同じ手順。CIで監査結果を保存する。
