# 有限量化作用域と LVL の意味保存接続

2026-12-02以降は非規範的な比較実験・補助証拠として保存する。特定処理系の利用はIssue #77の受入条件ではなく、SFM-AVLEの評価・認証・通常CIはLVL/Nemoの実行を要求しない。既存の局所意味保存検査は回帰試験として維持する。

（旧・Issue #77 第4基準の部分実装）先行契約 [lvl_scope_contract.json](lvl_scope_contract.json) はコミット `732ee21`、blob `9f3e4bb611f3fc3bc913eb1f57aa7ab08ebf64f0`。LVL B2 受入版 `c0f203d9297bf78b69a57ab125476ec5fca5b640` の JSON v1 形式と CLI 契約を対象とする。既存候補は変更しない。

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

参照推論器のみを実行した場合のステータスは `REFERENCE-UNVERIFIED` となる。さらに承認済みNemoのパスとSHA256を `--nemo` / `--nemo-sha256` で渡すと、各セルについて閉包候補の生成・LVLによる独立検査・別コマンドでの `verify` 呼出しを要求し、生成時のclosure IDを再検査時の期待IDに用いる。

追加契約 [lvl_evidence_contract.json](lvl_evidence_contract.json)（先行登録 `ee241ac`、blob `a1ff28231e4df0008904b4c385e11ccb2955a983`）に従い、実LVL実行時には新規の `--evidence-dir` を必須とする。各セルの入力JSON・応答JSON・閉包証明本体・再検証応答を保存し、元の両候補の表層文・構造軸・世界のマスク値と各ファイルのSHA-256を記録する（参照推論器のみの経路では証明ファイルを生成しない）。また、`context.json` に承認済み実行ファイルのハッシュ・期待ソースコミット・パーサーのハッシュを記録し、256セルすべてに成功した場合に限って `manifest.json` を書き出す。途中で中断したディレクトリは不完全な証拠とみなし、再利用や上書きは許可しない。

LVLの `program`・`facts`・`query` の各IDは64桁の小文字16進文字列、`format_version` は厳密な整数 `1` として検査する。さらに、生成時と再検証時の各IDが一致すること、および入力ファイル・証明本体が実行前後で変更されていないことを検証する。記録されたハッシュはファイル内容の同一性を示すものであり、証拠の真正性やソースコミットからのビルド由来を認証・証明するものではない。外部実行環境の信頼は利用者の責務とし、独立した変換検証・実LVL参照結果・LVL閉包検証は混同しない。

保存した閉包証明は、承認済みLVLを用いて各 `cell-NNN/input.json` と `cell-NNN/proof.bin` に対し `lvl verify <input.json> --proof <proof.bin> --kind closure --id <manifest.json に記録された closure_id>` を実行することで再検証できる。なお、保存機能の単体テストは模擬応答を用いたものであり、実LVLによる証明検証の実績を示すものではない。

一般量化のネイティブLVLフロントエンド、任意の領域、現実世界の真偽、B3機械証明、認証、現行性や認可は対象外。新規CIや実LVLの実行成功は、実際に確認するまで主張しない。

## 独立証拠バンドル検証器

追加契約 [lvl_bundle_contract.json](lvl_bundle_contract.json) は先行コミット `43e834c`、blob `885237fefac1e196102f172e07fdc82b40c73da8` で固定する。保存側とは別の検証経路で、登録された256セルを再列挙し、固定WasmとTavi復号、共通意味構造、Horn入力の再生成、金標準との照合を行う。保存された応答の型・ID・ステータス、ファイルのSHA-256、ディレクトリの正確な一覧、重複セル・欠落・余剰ファイルの拒否も検査する。JSONの重複キー・非有限値を拒否し、集計値の整数と浮動小数点数、真偽値を区別する。

書き込み側は全件保存後、公開前のマニフェスト候補とディスク上の証拠を照合し、`manifest.pending` へ排他的に書き込んだ後、同じディレクトリで `os.replace` により公開する。中断したディレクトリは完成扱いしない。電源断に対する耐久性や、悪意ある並行書き換えへの防御は保証しない。

```sh
PYTHONPATH=reference:. python -B -m research.lojban_tavi.lvl_bundle_verify /path/to/evidence /tmp/lojban-playground.html
# 閉包証明を実際に再検査する場合は記録と同一の承認済みLVLを指定
PYTHONPATH=reference:. python -B -m research.lojban_tavi.lvl_bundle_verify /path/to/evidence /tmp/lojban-playground.html --lvl /path/to/lvl --lvl-sha256 <approved-hash>
```

前者は保存内容の整合性の検査であり、実LVLの再検証は `NOT-RUN` とする。後者は保存された全256閉包証明を実LVLで再検査する。記録された `VERIFIED-COMPLETE` と今回の再検査ステータスは別項目で出力する。ハッシュだけで証拠の出所は認証できない。通常CIの閉包バンドル回帰は模擬実行であり、実LVL/Nemoの証明検査ではない。

## 実バイナリでの評価記録（2026-12-02）

通常CIの `NOT-RUN` は変更しない。別リポジトリの固定版CIで、実LVLによる参照推論、Nemoでの閉包生成とLVL検証、および独立再検証を各256セルで完了した。実行証拠と取得済みZIPの独立オフライン監査、適用範囲は [LVL_ACTUAL.md](LVL_ACTUAL.md) に記録する。
