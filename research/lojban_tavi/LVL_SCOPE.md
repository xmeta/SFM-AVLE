# 有限量化作用域と LVL の意味保存接続

#77 第4基準の部分実装。先行契約 [lvl_scope_contract.json](lvl_scope_contract.json) はコミット `732ee21`、blob `9f3e4bb611f3fc3bc913eb1f57aa7ab08ebf64f0`。LVL B2 受入版 `c0f203d9297bf78b69a57ab125476ec5fca5b640` の JSON v1 形式と CLI 契約を対象とする。既存候補は変更しない。

## 変換の意味

対象は、固定された非空の2×2領域と完全な真偽関係表に限定する。実際のロジバン固定Wasm復号とTavi復号から正規化された述語・引数方向・量化順・否定を取得する。各関係タプルは、真・偽の2系統（レール）のいずれか一方に必ず格納し、欠測値や非Boolean値は拒否する。外側否定は、ド・モルガン則および量化子の双対性に基づき、2つの量化子の反転と偽レールへの切替に変換する。

各外側変数の値について、内側全称はすべての具体原子を本体（body）に持つ1本のground Horn規則へ、内側存在は各具体原子を単独の本体に持つ規則へ展開する。外側量化も同様に `sat(ok)` を導出する規則へ変換する。内側の評価結果はそれぞれ有限集合上の論理積または論理和と一致し、同じ議論を外側にも適用すれば帰納的に元の命題と一致する。偽レールは完全な観測世界の明示値から構成するため、欠測を偽とみなさない。LVL本体には正のground Hornだけを渡す。元の発話の意味保存とLVLの閉包証明は別の責務である。

## 実行

正準断定の16構造×16世界＝計256セルを評価する。両候補から独立に変換し、ターゲットJSONのバイト一致と独立したground Horn固定点評価を検査する。#65の金標準・独立行列オラクル・Tavi実処理系の真理値にも照合する。通常CIではこの変換検証のみを実行し、LVL実行数は0、状態は `NOT-RUN` と明記する。

```sh
PYTHONPATH=reference:. python -B -m unittest research.lojban_tavi.test_lvl_scope_bridge -v
PYTHONPATH=reference:. python -B -m research.lojban_tavi.lvl_scope_bridge /tmp/lojban-playground.html
```

LVLは非公開リポジトリのため、通常CIに別リポジトリの権限を追加しない。利用者が承認したビルド済みLVLバイナリとSHA256を明示指定する場合にのみ、実CLIを起動する。

```sh
PYTHONPATH=reference:. python -B -m research.lojban_tavi.lvl_scope_bridge /tmp/lojban-playground.html --lvl /path/to/lvl --lvl-sha256 <approved-hash> --evidence-dir /path/to/new-evidence
```

参照推論器のみを実行した場合のステータスは `REFERENCE-UNVERIFIED` となる。さらに承認済みNemoのパスとSHA256を `--nemo` / `--nemo-sha256` で渡すと、各セルについて閉包候補の生成・LVLによる独立検査・別コマンドでの `verify` 呼出しを要求する。生成時のclosure IDを再検査時の期待IDに用いる。追加契約 [lvl_evidence_contract.json](lvl_evidence_contract.json)（先行登録 `ee241ac`、blob `a1ff28231e4df0008904b4c385e11ccb2955a983`）に従い、実LVL実行時には新規の `--evidence-dir` を必須とする。各セルの入力JSON・応答JSON・閉包証明本体・再検証応答を保存し、元の両表層・構造軸・世界maskと各ファイルのSHA-256を記録する。参照経路では証明は生成しない。`context.json` に承認済み実行ファイルのハッシュ・期待ソースコミット・パーサーのハッシュを記録する。256セルすべてに成功した場合に限って `manifest.json` を書き出す。中断ディレクトリは不完全な証拠であり、再利用・上書きしない。LVLの `program`・`facts`・`query` IDは64桁小文字hex、format_versionは厳密整数として検査する。生成時と再検証時のIDの一致と、入力・証明本体が変更されていないことを要求する。保存されたハッシュは同一性の記録であって証拠の真正性や由来の認証ではない。実行ファイルのハッシュは照合するが、ソースコミットからのビルド由来を証明するものではない。外部実行環境の信頼は利用者の責務とする。独立した変換検証・実LVL参照結果・LVL閉包検証は混同しない。

保存した閉包証明は、承認済みLVLを用いて各 `cell-NNN/input.json` と `cell-NNN/proof.bin` に対し `lvl verify ... --kind closure --id <manifestに記録されたclosure_id>` を実行することで再検証できる。保存機能の単体テストは模擬応答によるもので、実LVL証明検証の実績ではない。

一般量化のネイティブLVLフロントエンド、任意の領域、現実世界の真偽、B3機械証明、認証、現行性や認可は対象外。新規CIや実LVLの実行成功は、実際に確認するまで主張しない。
