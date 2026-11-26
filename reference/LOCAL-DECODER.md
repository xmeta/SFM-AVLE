# ローカルLLMによる公開開発用 decoder trial

既存の decoder trial runner を、ローカルで稼働する OpenAI 互換の `POST /v1/chat/completions` の限定的な契約へ接続する。標準ライブラリのみ使用。実モデルの性能証拠や正式C1/CVL/認証を主張しない。

## 1. ローカルサーバーの準備

サーバーを 127.0.0.1 または ::1 のポートで起動する。llama.cpp 等のサーバーについては、使用する版がこの契約を満たすことを確認する。ホスト名、非ループバックIP、リダイレクト、proxy、認証付きremote endpointは対象外。ローカルサーバー自身が外部転送しない保証はない。

config.json の例（model_id はサーバーの応答 model と完全一致する値へ、model_revision は使用者が把握した実リビジョンへ置換）:

```json
{"schema":"sfm-avle-local-chat-config/v1","host":"127.0.0.1","port":8080,
 "model_family":"example-family","model_id":"example-model","model_revision":"replace-with-actual-revision",
 "temperature":0,"max_tokens":1024,"http_timeout_seconds":60}
```

model-evidence はモデルファイルのSHA-256、取得元・リビジョン、サーバー版、起動設定等を記録した秘密情報を含まない原本。自動的にモデルの実体を特定する機能ではない。実際の重み・設定と一致することは外部監査が必要。温度0も決定性を保証しない。

## 2. 評価入力の準備と実行

公開開発用KNOWN benchmark、言語固有の surfaces、正解を含まない言語仕様を準備する（[DECODER-TRIAL.md](DECODER-TRIAL.md)）。本機能は自然言語翻訳や言語固有表現の自動生成を行わない。評価者が表現の忠実性を確認する。

```sh
export PYTHONPATH=reference
python -m sfm_avle_ref.local_decoder prepare \
  --benchmark known.json --surfaces surfaces.json --specification language.txt \
  --config config.json --model-evidence model-evidence.txt \
  --trial-id trial-001 --preregistration-id study-001 \
  --execution-kind MODEL-ATTESTED --timeout-seconds 90 --bundle-dir trial-001

python -m sfm_avle_ref.local_decoder run \
  --benchmark trial-001/benchmark.json --surfaces trial-001/surfaces.json \
  --specification trial-001/specification.txt --config trial-001/config.json \
  --model-evidence trial-001/model-evidence --plan trial-001/plan.json \
  --adapter-manifest trial-001/adapter-manifest.json --output trial-001/report.json
```

prepare はAPIへ接続せず、新規ディレクトリへ5入力原本・config・model evidenceを保存する。失敗途中に作成された不完全なディレクトリは実行せず、新しいディレクトリで再作成する。登録IDは自己申告であり、独立事前登録の代替ではない。run はコード・config・model evidenceの実体バイトのdigestとplan/manifestの整合性を検査し、config digestを各adapter起動時にも検査する。参照実装全体のdigestは既存runnerが記録する。モデル証拠ファイルの内容の真正性、サーバーが設定を遵守したこと、サーバー実体・重みとの一致は未検証。出力先の同一ファイルシステムでのpublicationを事前確認するが、後発のディスク不足や権限変更等は防げない。

## 3. APIの範囲と失敗

1項目につき1回、固定system promptとJSON requestをuser messageとして送信する。item ID/goldはrunnerから渡さないが、仕様や表現自体の漏洩、サーバーの状態・学習汚染を保証しない。model, temperature, max_tokens, stream=false, n=1 を指定し、応答 model の完全一致、choice 1個、assistant messageを要求。content文字列をそのまま返し、Markdown除去やJSON修復をしない。明示refusalかつnull contentのみ abstain に変換。HTTP非200・上限超過・不正API envelope・通信エラーは adapter failure、モデルの不正JSONは成功transport上のINVALID-RESPONSE。finish_reasonで救済しない（生成されたcontentをそのまま判定）。HTTP応答は2MBまで読み込む。HTTP timeoutはsocket操作単位、親runnerのtimeoutはそれより長く設定する。usage/finish_reason/HTTP envelopeの原本は未保存、streaming・総予算・checkpoint・サーバー側キャンセルは未実装。

CIでは実HTTP loopback fixtureとsubprocessを使用するが、実モデル/API課金は発生しない。実LLMへの試行は別途実施し、報告を公開開発証拠として保持する。
