# 有限量化作用域と LVL の意味保存接続

#77 第4基準の部分実装。先行契約 [lvl_scope_contract.json](lvl_scope_contract.json) はコミット `732ee21`、blob `9f3e4bb611f3fc3bc913eb1f57aa7ab08ebf64f0`。LVL B2 受入版 `c0f203d9297bf78b69a57ab125476ec5fca5b640` の JSON v1 と CLI を対象とする。既存候補は変更しない。

## 変換の意味

固定された非空の2×2領域と完全な真偽関係表に限る。実際のロジバン固定Wasm復号とTavi復号から正規化された述語・引数方向・量化順・否定を取得する。各関係タプルを真・偽の二つのレールの一方に必ず格納する。欠測や非Booleanを拒否する。外側否定をDe Morgan/量化双対により二つの量化子の反転と偽レールへの切替に変換する。

各外側変数の値について、内側全称は全具体原子を本文に持つ一つのground Horn規則、内側存在は各原子からの単項本文規則に展開する。外側量化も同様に `sat(ok)` を導出する規則へ変換する。各内側結果は有限集合上の論理積または論理和と一致し、同じ議論を外側にも適用すれば帰納的に元の命題と一致する。負レールは完全な観測世界の明示値から作るので、欠測を偽とみなさない。LVL本体には正のground Hornだけを渡す。元の発話の意味保存とLVLの閉包証明は別の責務である。

## 実行

正準断定16構造×16世界＝256セル。両候補から独立に変換し、ターゲットJSONのバイト一致と独立したground Horn固定点評価を検査する。#65の金標準・独立行列オラクル・Tavi実処理系の真理値にも照合する。通常CIはこの変換検証のみ。LVL実行数は0、状態はNOT-RUNと明記する。

```sh
PYTHONPATH=reference:. python -B -m unittest research.lojban_tavi.test_lvl_scope_bridge -v
PYTHONPATH=reference:. python -B -m research.lojban_tavi.lvl_scope_bridge /tmp/lojban-playground.html
```

LVLは非公開リポジトリのため、通常CIに別リポジトリの権限を追加しない。利用者が承認したビルド済みLVLバイナリとSHA256を明示指定する場合にのみ、実CLIを起動する。

```sh
PYTHONPATH=reference:. python -B -m research.lojban_tavi.lvl_scope_bridge /tmp/lojban-playground.html --lvl /path/to/lvl --lvl-sha256 <approved-hash>
```

参照推論器のみなら REFERENCE-UNVERIFIED。さらに承認済みNemoのパスとSHA256を `--nemo` / `--nemo-sha256` で渡すと、各セルに閉包候補の生成とLVL独立検査、別のverify呼出しを要求する。生成時のclosure IDを再検査時の期待IDに用いる。入力・証明のSHA256、IR IDs、closure IDと結果を記録するが、証明本体は一時ディレクトリで消去される。実行ファイルのハッシュは照合するがソースコミットからのビルド由来の証明ではない。外部実行環境の信頼は利用者の責務。独立した変換検証・実LVL参照結果・LVL閉包検証は混同しない。

一般量化のネイティブLVLフロントエンド、任意の領域、現実世界の真偽、B3機械証明、認証、現行性や認可は対象外。新規CIや実LVL実行成功は確認前に主張しない。
