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

prepare はAPIへ接続せず、新規ディレクトリへ5入力原本・config・model evidenceを保存する。失敗途中に作成された不完全なディレクトリは実行せず、新しいディレクトリで再作成する。登録IDは自己申告であり、独立事前登録の代替ではない。run はコード・config・model evidenceの実体バイトのdigestとplan/manifestの整合性を検査し、config digestを各adapter起動時にも検査する。prepare時の参照実装全体のdigestをplanとmanifestに固定し、run前に一致を検査する。評価器変更時は新しいbundleを準備する。実行時のdigestも既存runnerが記録する。旧draft bundleは再準備が必要。モデル証拠ファイルの内容の真正性、サーバーが設定を遵守したこと、サーバー実体・重みとの一致は未検証。出力先の同一ファイルシステムでのpublicationを事前確認するが、後発のディスク不足や権限変更等は防げない。

## 3. APIの範囲と失敗

1項目につき1回、固定system promptとJSON requestをuser messageとして送信する。item ID/goldはrunnerから渡さないが、仕様や表現自体の漏洩、サーバーの状態・学習汚染を保証しない。model, temperature, max_tokens, stream=false, n=1 を指定し、応答 model の完全一致、choice 1個、assistant messageを要求。通常のcontent文字列をそのまま返し、Markdown除去やJSON修復をしない。明示refusalかつnull contentはabstain。stop/lengthで明示null content、要求していないtool/function call、content_filterは空の採点入力に変換しINVALID-RESPONSE（0点）。lengthで文字列contentがある場合はそのまま採点する。未知finish_reason、欠落content、未対応content型、HTTP非200・上限超過・不正API envelope・通信エラーはadapter failure。finish_reasonはstop/length/tool_calls/function_call/content_filterまたはnull/欠落（文字列content等の対応範囲内）を許容する。HTTP応答は2MBまで読み込む。単一の正しいContent-Length、拡張・trailerなしの厳格なchunked、接続終了で区切るclose-delimitedをサポート。矛盾するframing header、宣言長未達、chunk終端不正・未完は失敗。close-delimitedはEOF自体が終端であり、完全なJSONの後に意図しない切断が起きたかは識別不能。HTTP timeoutはsocket操作単位、親runnerのtimeoutはそれより長く設定する。各rowに許可リスト方式の機械可読なadapter_diagnostic（reason、finish_reason、HTTP status）を追加する。未知finish_reasonの文字列や応答内容を診断に出さない。汎用runnerは明示的なdiagnostics_parser指定時だけ追加情報を保存する。HTTP envelope原本は未保存（stdoutは採点入力であり、明示生成失敗の空入力はHTTP原本ではない）、streaming・総予算・checkpoint・サーバー側キャンセルは未実装。

CIでは実HTTP loopback fixtureとsubprocessを使用するが、実モデル/API課金は発生しない。実LLMへの試行は別途実施し、報告を公開開発証拠として保持する。

## 4. 任意のサーバー報告使用量（adapter 1.2.0）

成功envelopeの `usage` から prompt_tokens/completion_tokens/total_tokens のみを取得する。非負の整数（bool不可、各2^63−1以下）かつ total=prompt+completion を要求。未知の追加フィールドは保存しない。欠落/nullはMISSING、型・値・和の矛盾はINVALID、正常値はREPORTED。通信・envelope障害/親timeoutは採点契約どおり、usageはNOT-APPLICABLEまたはUNVERIFIED。使用量の欠落や不正だけでは採点・停止・再試行を変更しない。診断v2は正規化stderrのhashと長さを照合して集計し、照合できない投影はUNVERIFIED。reportのserver_reported_usageには各状態の件数、報告分だけの合計（0件ならnull）、n_planned/n_observed、全予定分の取得可否を明示する。部分合計を全件費用と扱わない。API報告値であり、独立したtokenizer計測、内部計算量、cache節約量、エネルギー、課金を意味しない。HTTP envelope原本は保存しない。旧v1原本は実行時の固定参照を用いて監査し、今回の実行中studyも変更しない。
