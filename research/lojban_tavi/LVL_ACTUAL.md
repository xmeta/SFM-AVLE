# 有限量化断片に対する外部検証器の実験記録

Issue #77 における非規範的な補助証拠である。2026-12-02の方針修正により、特定処理系との接続は受入条件としない。既存の量化・証拠・バンドル契約は歴史的実験の再現用に保持するが、SFM-AVLEの評価・認証にLVLは必須ではない。

## 実行の固定情報

- SFM-AVLE: `fc40b7315b78d2684c4c4b3873587dd0ed107e9b`（#87マージ）
- LVL: `c0f203d9297bf78b69a57ab125476ec5fca5b640`（B2受入版）
- LVL研究PR: [xmeta/lojban-verified-logic#70](https://github.com/xmeta/lojban-verified-logic/pull/70)、HEAD `e4d290d8f92cbb6b0763e499c1871f72246d4e85`。CI checkoutはPR merge ref `9401c93b00b03ff74fd11d1c6d36dcfb494556e4`（ログとbuild-contextが一致）。研究PRは方針修正により未マージで終了したが、実行履歴とコミットは保持する。
- [実行run 46813455241](https://github.com/xmeta/lojban-verified-logic/actions/runs/46813455241)、job `143229152772`（2026-12-02、全ステップ成功）。ログの実出力は `Actual LVL reference 256/256; closure 256/256; independent replay 256/256`。
- LVL executable SHA-256: `9d6db6ab6a12edf6d506a83854c4819209ae9e81d95a3b5aac896ce0ef6b72ae`。実行環境は Rust/Cargo 1.97.1、Python 3.12.16、Node 22.23.5、Nemo CLI 0.10.1。Nemo archive SHA-256 `2f659c3803fa7b9a4ce1c9449803038e04562d74d83e5cd325cca43b4fcdd6f9`、実行ファイルSHA-256 `c40cf3c07d52d4e78d8562353beeed53d0db1ec96d9364b04e1a063c4fb37308`。
- [artifact 15572406501](https://github.com/xmeta/lojban-verified-logic/actions/runs/46813455241/artifacts/15572406501)（897,512 bytes、SHA-256 `b64b6d0e438c94b323d8ca3d35b38f2a02765373543200cf155f714fd729d160`）。有効期限は 2027-03-02T04:56:28Z。成果物本体はこのPRへ複製していないため、期限切れ前の別途保存または固定版での再生成が必要である。

## 実測値と別実装監査

16構造×16世界の共通分母で、実LVL参照推論 256/256、Nemo候補生成とLVL閉包検証 256/256、別コマンドによる保存証明の再検証 256/256 を確認した（真128・偽128）。参照結果のステータスは `REFERENCE-UNVERIFIED`、閉包は `VERIFIED-COMPLETE` である。このCI記録と後述のオフライン監査は別個の証拠として扱う。

実際のZIPをダウンロードしてGitHubメタデータのSHA-256と一致することを確認したうえで、別実装 [audit_lvl_actual.py](audit_lvl_actual.py) を手元で実行し、全1,545ファイルの一覧とCRC、1,536セルファイルのSHA-256、両モード256セルの入力・ID・真理値・モデル原子数の一致、256閉包証明の先頭P/E/Q IDとdomain-separated closure ID、モデル原子数、再検証報告のmanifestハッシュを照合した。独立した2×2行列オラクルとも全件一致した。監査結果は [lvl_actual_audit_result.json](lvl_actual_audit_result.json) に記録している。

```sh
python -B -m research.lojban_tavi.audit_lvl_actual /path/to/github-actions-artifact-15572406501.zip > /tmp/actual-audit.json
cmp /tmp/actual-audit.json research/lojban_tavi/lvl_actual_audit_result.json
```

この監査は固定されたZIPに対するオフライン検証に限定され、ハッシュ一致を出所認証とは解釈しない。手元でLVLを再ビルドして証明本体を再検証したわけではない（`local_proof_replay=NOT-RUN`）。実際の証明検査は上記のCI内で実行済みであり、固定ドライバは研究PRの履歴に残る。再生成は未確認であり、恒常的な連携や再生成の保守は本研究の要求としない。

## 証拠の利用範囲

本記録が追加する証拠は、固定された有限量化断片の外部検証に限られる。第4基準は、処理系から独立した金標準による量化・束縛・二項関係、新規原子、誤り耐性の既存結果を個別に査読して判断するため、本記録だけで第4基準の完了を宣言しない。第5基準（人間・AI・音声の実証）は未完了である。一般の一階述語論理、任意の多項関係、現実世界の真偽、現行性・認可、B3機械証明、言語全体の優位性、認証効果は主張しない。
