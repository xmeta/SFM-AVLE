# PAIR-COMPアーカイブのオフライン自動監査

#53と#54の原本を別々に監査する。42原本（1,446,822 bytes）と2派生ファイル、合計228実行記録。元実験と追加実験はどちらもNOT-ASSESSABLE。重複項目を合算せず、比較nullを維持する。固定indexのhash、ファイル/ディレクトリ集合、全原本/派生hashとサイズを検査する。READMEは説明文書として存在を検査するがhash pinの対象外。捕捉済みbytesを私有snapshotへ保存し、元参照commit 1d1a5a48e78dc9f6706a63a077ae8a10df72ae1b と診断commit c657576343246021136fc948c09db28b828326c6 のクリーンな別checkoutで検証する。元summarize、元診断、固定された保存wrapperのsummarizeのみを実行し、保存JSONとの一致、停止理由、使用量、命題別分母、未完了判定を検証。snapshotとlive原本を監査後に再照合。追加wrapperのprepare/runは呼ばない。

```sh
python -B validation/empirical/audit_composition_archives.py \
  --parent validation/empirical/openrouter-composition-20261127 \
  --supplement validation/empirical/openrouter-composition-en-supplement-001 \
  --reference-checkout /path/to/original-reference \
  --diagnostics-checkout /path/to/original-diagnostics
```

同じ引数でtest_composition_archive_audit.pyを実行し、改変原本/派生/runner/index、欠落・追加・symlink、誤参照を拒否することを確認できる。両checkoutはアーカイブや相互の内側に置かない。CIはPython 3.11/3.12、既存PAIR-REL監査を維持。子プロセスは-I -B、限定envでAPIキーを引き継がない。信頼されたローカルホスト/checkout前提で、OSネットワーク隔離・敵対環境耐性を保証しない。元参照と保存診断の再計算であり独立実モデル再現・独立gold/課金監査ではない。正式指標/CVL/認証効果なし。
