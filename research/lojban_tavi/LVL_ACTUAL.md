# 実LVLによる有限量化断片の受入証拠

Issue #77 第4基準の受入候補。既存の量化・証拠・バンドル契約は変更しない。

## 実行の固定情報

- SFM-AVLE: `fc40b7315b78d2684c4c4b3873587dd0ed107e9b`（#87マージ）
- LVL: `c0f203d9297bf78b69a57ab125476ec5fca5b640`（B2受入版）
- LVL研究PR: [xmeta/lojban-verified-logic#70](https://github.com/xmeta/lojban-verified-logic/pull/70)、HEAD `e4d290d8f92cbb6b0763e499c1871f72246d4e85`。CI checkoutはPR merge ref `9401c93b00b03ff74fd11d1c6d36dcfb494556e4`（ログとbuild-context一致）。研究PR自体の査読・恒久保持は別判断。
- [実行run 46813455241](https://github.com/xmeta/lojban-verified-logic/actions/runs/46813455241)、job `143229152772`。2026-12-02、全ステップ成功。ログの実出力 `Actual LVL reference 256/256; closure 256/256; independent replay 256/256`。
- LVL executable SHA-256: `9d6db6ab6a12edf6d506a83854c4819209ae9e81d95a3b5aac896ce0ef6b72ae`。Rust/Cargo 1.97.1、Python 3.12.16、Node 22.23.5、Nemo CLI 0.10.1。Nemo archive SHA-256 `2f659c3803fa7b9a4ce1c9449803038e04562d74d83e5cd325cca43b4fcdd6f9`、実行ファイルSHA-256 `c40cf3c07d52d4e78d8562353beeed53d0db1ec96d9364b04e1a063c4fb37308`。
- [artifact 15572406501](https://github.com/xmeta/lojban-verified-logic/actions/runs/46813455241/artifacts/15572406501)、897512 bytes、SHA-256 `b64b6d0e438c94b323d8ca3d35b38f2a02765373543200cf155f714fd729d160`。有効期限は2027-03-02T04:56:28Z。成果物本体はこのPRへ複製しない。期限切れ前の別途保存または固定版での再生成が必要。

## 実測値と別実装監査

16構造×16世界の共通分母で、実LVL参照推論256/256、Nemo候補生成とLVL閉包検証256/256、別コマンドによる保存証明の再検証256/256。真128・偽128。参照結果は `REFERENCE-UNVERIFIED`、閉包は `VERIFIED-COMPLETE`。このCIの記録と、後述のオフライン監査は別の証拠。

実際のZIPをダウンロードし、GitHubメタデータのSHA-256と一致することを確認。別実装 [audit_lvl_actual.py](audit_lvl_actual.py) を手元実行し、全1545ファイルの一覧とCRC、1536セルファイルのSHA-256、両モード256セルの入力・ID・真理値・モデル原子数の一致、256閉包証明の先頭P/E/Q IDとdomain-separated closure ID、モデル原子数、再検証報告のmanifestハッシュを照合した。独立した2×2行列オラクルとも全件一致した。結果は [lvl_actual_audit_result.json](lvl_actual_audit_result.json)。

```sh
python -B -m research.lojban_tavi.audit_lvl_actual /path/to/github-actions-artifact-15572406501.zip > /tmp/actual-audit.json
cmp /tmp/actual-audit.json research/lojban_tavi/lvl_actual_audit_result.json
```

この監査は固定されたZIPに限定し、ハッシュ一致を出所認証と解釈しない。手元でLVLを再ビルドして証明本体を再検証したわけではない（local_proof_replay=NOT-RUN）。実際の証明検査は上記CI内で実行済み。第三者はLVL研究PRの固定ドライバで再生成可能であるが、研究PRの承認・再生成は未確認。

## 受入判断

第4基準の対応断片に対して、量化・束縛・二項関係（多項関係の限定断片）、新規原子、単一データビット故障の条件付き検出・再送、および実LVL接続の証拠が揃った。第4基準のチェックはこの記録の査読・受入後に判断し、現時点では変更しない。第5基準（人間・AI・音声の実証）は未完了。一般の一階述語論理、任意の多項関係、現実世界の真偽、現行性・認可、B3機械証明、言語全体の優位性、認証効果は主張しない。
