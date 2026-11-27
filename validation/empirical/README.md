# 実モデル観測アーカイブのオフライン監査

対象は #48 で保存された `openrouter-20261127` のみ。正式指標・CVL・認証には影響しない。原本・採点条件は変更しない。

元参照commit `61dda2e021311bf5cdfedf0a2ec69e2aa89b9317` のクリーンな別checkoutを準備する。現在のcheckoutから次を実行する（ネットワークによるcheckout取得は事前に済ませる）。

```sh
python validation/empirical/audit_openrouter_20261127.py \
  --archive validation/empirical/openrouter-20261127 \
  --reference-checkout /path/to/original-reference
```

固定index digest、ファイル集合・67原本のSHA-256/総バイト数、旧参照commit・ソースdigest、旧参照のsummarize再構成、失敗2件の状態、成功144件の採点・使用量・対応表を検査する。index/README以外の原本67ファイルを固定する。READMEは説明資料であり独立したハッシュ固定対象ではない。別checkoutに対して隔離Pythonで実行し、APIキーを引き継がず推論を呼ばない。Git/ファイル/実行環境の信頼を前提とする（OSネットワーク隔離や悪意ある改変環境への耐性は保証しない）。終了0は保存観測監査の成功、2は監査失敗。結果は標準出力に出し原本を書き換えない。改変、index変更、追加/欠落ファイル、symlink、誤参照を拒否する負例をCIで実行する。

API報告料金・モデル真正性・独立gold監査・実モデル再現・公式認証は保証しない。ローカルLLM実行要件はクラウド試行で充足しない。
