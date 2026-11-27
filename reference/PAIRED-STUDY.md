# PAIR-REL-STUDY/1.0.0：対応付きdecoder比較の実行

公開開発用の3言語限定文法を、同じモデル・設定・正解集合で各48回試行する。各armを1回だけ、指定順に実行。arm内は既存runnerの項目ID順。比較は全armが計算可能なときだけ行い、同じitem IDのexact recoveryを2×2の対応表と差 A−B で報告する。有限集合の記述統計で、信頼区間・有意差・言語の因果効果・正式C1/C3/CVL/認証を主張しない。

## 準備・実行

既存の[ローカル接続](LOCAL-DECODER.md)のconfig/model-evidenceを用意する。初版PAIR-REL/1.0.0のmanifest原本SHA-256を、PR #43のCI成果物（run 45915291410, artifact 15162086098）から固定した。取得したZIPのSHA-256はGitHubの記録と照合済み。原本manifestを `reference/fixtures/PAIR-REL-1.0.0-manifest.json` に長期保管し、CIでバイト一致と全対象ファイルのdigestを検証する。将来の変更でhashが異なる場合、同じcorpus IDでの実行を拒否する。バージョンを変更し、旧原本と固定値は保全すること。独立した事前登録の証明ではない。

```sh
export PYTHONPATH=reference
python -m sfm_avle_ref.paired_study prepare \
  --config config.json --model-evidence model-evidence.txt \
  --study-id study-001 --preregistration-id registration-001 \
  --execution-kind MODEL-ATTESTED --timeout-seconds 90 \
  --order ja en mini --bundle study-001
```

prepareは通信せず、全armのplan、manifest、共通benchmark、各仕様/表現、config、model-evidenceとstudy-manifestを新規ディレクトリに保存する。標準出力に出るstudy-manifestのSHA-256を外部の登録記録に保存し、原本とともに保全する。次のコマンドのHASHには**外部保管した値**を使用する。同じディレクトリから都度hashを再計算するだけでは事前固定にならない。

```sh
python -m sfm_avle_ref.paired_study verify --bundle study-001 --study-sha256 HASH
python -m sfm_avle_ref.paired_study run --bundle study-001 --study-sha256 HASH \
  --output-directory study-001-result
```

全armの入力ファイルと参照評価器、順序、失敗規則を実行前に再構築・照合する。armごとにも検証し、各armレポートを別の新規出力ディレクトリに即時保存する。出力はno-clobber。途中で基盤障害を含むarmはそのarm内の全試行を収集して停止、後続armは未開始とする。欠測除外、0点補完、再試行をしない。例外時は保存済みarmを残し、可能ならNOT-ASSESSABLEのstudy-reportを保存する。プロセス強制終了、ディスク障害などでは最終reportがない場合がある。自動再開は未実装。失敗したattemptも保管し、再実行を独立反復とみなさない。各armのexact recoveryは個別に記録するが全3armがCOMPUTEDでなければpaired comparisonはnull。raw arm reportのhashを保持する。

計画上の上限は144回のadapter起動（3×48）、要求completion token上限の総和は144×max_tokens。実際のサーバー側使用量、プロンプト費用、総実行時間、サーバー側の再試行/キャンセルは制御していない。順序の交絡、言語説明の使用言語、モデル既有知識、トークナイザ、言語習得コストも未統制。共通出力指示への形式適合性とcanonical CMR recoveryは別であり、metadata除去などの既存canonicalization契約を維持する。

CIのstudy試験は合成されたarm reportと既存ローカル接続試験であり、実LLM性能ではない。
