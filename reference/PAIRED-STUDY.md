# PAIR-REL-STUDY/1.0.0・PAIR-COMP-LOCAL-STUDY/1.0.0：対応付きdecoder比較の実行

公開開発用の3言語限定文法を、同じモデル・設定・正解集合で各48回（PAIR-REL、既定）または各96回（PAIR-COMP）試行する。各armを1回だけ、指定順に実行。arm内は既存runnerの項目ID順。比較は全armが計算可能なときだけ行い、同じitem IDのexact recoveryを2×2の対応表と差 A−B で報告する。有限集合の記述統計で、信頼区間・有意差・言語の因果効果・正式C1/C3/CVL/認証を主張しない。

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

計画上の上限はPAIR-RELで144回（3×48）、PAIR-COMPで288回（3×96）のadapter起動、要求completion token上限の総和は各起動上限×max_tokens。任意のサーバー報告token使用量を記録するが、実際のサーバー側使用量、プロンプト費用、総実行時間、サーバー側の再試行/キャンセルは制御していない。順序の交絡、言語説明の使用言語、モデル既有知識、トークナイザ、言語習得コストも未統制。共通出力指示への形式適合性とcanonical CMR recoveryは別であり、metadata除去などの既存canonicalization契約を維持する。

各arm reportはplan、入力digest、manifest、local evidence、全itemのrequest/gold/surfaceとの照合に加え、保持済みstdoutのhex・長さ・SHA-256を検査し、既存judgeでstatusとdecoded CMRを再判定する。上限超過stdoutは原本未保持のため再判定不能だが、length/digest形式とINVALID-RESPONSE契約を確認し、retention集計で区別する。通信障害のreturncode/状態矛盾は拒否する。検証失敗時は可能な範囲で別名unverified-reportを保存し、統合比較に使用しない。これは内部整合性の検査であり、悪意あるadapterやモデル真正性の証明ではない。stderr原本や上限超過stdoutの原本digestは再計算できない。

CIには合成arm reportの単体試験と、実際のloopback HTTP・subprocess経由でCLI prepare/verify/runを通すPAIR-REL全144項目・第二armでHTTP 503となる96項目、PAIR-COMP全288項目・第二arm障害時192項目の合成E2E試験がある。goldを知るtest doubleを使用するため実LLM性能ではない。

## PAIR-COMPのローカル実行

prepareに `--corpus-id PAIR-COMP/1.0.0` を指定する。protocolは `PAIR-COMP-LOCAL-STUDY/1.0.0`。固定manifest SHA-256 `6243cde572a67dc36f5a86e9a31e9d88b43916a6509b449bc2fe59d5b34b0a13` とGit保存9原本を照合する（OpenRouterと共通の凍結検証）。96×3=288 adapter起動、最大要求出力288×max_tokens。既定のPAIR-REL protocol・48件・144回・停止契約は変更しない。ローカルでは従来どおり基盤障害があっても当該armを収集して停止し、後続armは未開始、全arm完了まで比較null。追加実験を既存クラウド研究に混ぜない。実モデルの準備には別途モデル/サーバー/設定の固定と新規事前登録が必要。合成loopback結合試験は全288件と第二arm失敗停止192件を検証するが実モデルの性能・使用量ではない。

新しいローカルadapterのstudy-reportは各armの `server_reported_usage` も別項目で記録する。未開始/未検証armはnull。取得欠落・不正は完全復元率の判定に影響せず、取得済み分のみの合計を全件比較に使用しない。原本は元の固定参照で検証し、実行済み/実行中bundleの再prepareや既存観測への遡及適用はしない。詳しくは [LOCAL-DECODER.md](LOCAL-DECODER.md)。
