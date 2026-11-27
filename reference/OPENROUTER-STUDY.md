# OpenRouter無料モデルによるPAIR-REL比較試験

既存local decoderとは別の公開開発用経路。Python標準ライブラリのみ。GPU不要。OpenRouterのモデル/プロバイダーの応答値は照合するが、実際の重み、バックエンド、リビジョン、課金明細の独立検証ではない。非公開・隠し認証データは送信しない。送信内容は固定PAIR-REL/1.0.0の表現・限定仕様・既存system promptのみ（公開開発用であり、リポジトリ自体の公開を意味しない）。外部サービスへの送信に同意した場合だけ実行する。モデル証拠・gold・API keyをpromptに含めない。

## 無料枠の方針

2026-11-27確認: [OpenRouter無料モデル](https://openrouter.ai/collections/free-models/) は `:free` variantを通常50リクエスト/日、20/分に制限（$10以上の購入で上限増加）。失敗も消費。今後の変更、他利用、モデル/プロバイダー独自制限があり、残枠は自動取得しない。1 arm=48 request、完了から24時間以上空けて次のarmを起動する。実際の残枠が48以上あることを利用者が確認・申告する。各応答後3.2秒以上空ける。並列実行しない。429/402や通信・契約異常で即停止し再試行しない。途中失敗は評価不能。料金0の固定モデルとプロバイダーだけを要求し、max_priceのprompt/completion/requestを0、fallbackをfalse。API応答のmodel/providerを固定値と照合、usage.cost=0と型の正しいtoken usageを要求する。APIキーは専用の無料試験用を用い、有料利用を避ける設定を利用者側でも確認する。価格制約はAPI契約に依存し、応答costの照合は事後確認であり絶対的な請求保証ではない。公式[ルーティング](https://openrouter.ai/docs/guides/routing/provider-selection)を参照。無料枠の日次制御はこのbundleと結果ディレクトリの範囲のみで、他のキーや他の実験を含むアカウント全体の制限ではない。OpenRouter内部の再試行・遅延・取消は保証しない。

## 準備

[APIキー作成](https://openrouter.ai/keys)（チャット、git、設定ファイルにキーを書かない）。[無料モデル一覧](https://openrouter.ai/collections/free-models/)から現在稼働する固定モデルを選択し、モデルページで無料提供先のslugと応答provider名を確認する。例のモデルは候補であって利用可能性を保証しない。 `openrouter/free` と自動ルーターは不可（モデルを固定できない）。

```json
{
  "schema": "sfm-avle-openrouter-free-config/v1",
  "model_family": "gemma",
  "model_id": "google/gemma-4-31b-it:free",
  "model_revision": "caller-attested-catalog-revision",
  "provider_slug": "replace-with-provider-slug",
  "provider_name": "Replace with exact response provider name",
  "temperature": 0,
  "max_tokens": 1024,
  "http_timeout_seconds": 60
}
```

model-evidence.txtにはモデルURL、provider slug/name、確認日時、公開リビジョン情報（未確認なら未確認と記す）、設定、無料料金根拠を記録する。キーを含めない。model_revisionは実重みの証明でなく申告値。config.jsonと証拠ファイルを準備したら以下を実行する。prepare/verifyはAPIキー不要、通信なし。

```sh
export PYTHONPATH=reference
python -m sfm_avle_ref.openrouter_study prepare \
  --config config.json --model-evidence model-evidence.txt \
  --study-id or-pilot-001 --preregistration-id issue-45 \
  --timeout-seconds 90 --order ja en mini --bundle or-pilot-001
```

出力されたmanifest SHA-256を外部事前登録記録に保管する。全armの入力・参照評価器・設定・順序・失敗規則を事前束縛する。実験中に変更すると拒否する。

```sh
python -m sfm_avle_ref.openrouter_study verify \
  --bundle or-pilot-001 --study-sha256 HASH

# WSL/bash: キーをシェル履歴に残さず設定
read -rsp 'OpenRouter API key: ' OPENROUTER_API_KEY
echo
export OPENROUTER_API_KEY

# その時点の実際の残枠を確認して申告（例: 50）
python -m sfm_avle_ref.openrouter_study run-arm \
  --bundle or-pilot-001 --study-sha256 HASH \
  --remaining-requests 50 --ack-public-cloud
unset OPENROUTER_API_KEY
```

同じrun-armコマンドを、前のarmがCOMPUTEDかつ完了から24時間以上経過し、残枠48以上を確認してから次の日に1回実行する。自動スケジュールはなし。run-armは次の固定armを選択する。結果はbundleの兄弟ディレクトリ `or-pilot-001.results` に保存され、attempt markerを通信前にno-clobberで作成する。失敗または中断時は既存attemptを残し、再実行しない。新規研究を行う場合は別studyとして登録し、失敗研究も報告する。時計・保存ファイルの信頼が前提で、別コピーや別studyによる制限回避を防ぐアカウント全体の仕組みではない。ディスク障害・強制終了時はmarkerだけが残る場合がある。

```sh
python -m sfm_avle_ref.openrouter_study summarize \
  --bundle or-pilot-001 --study-sha256 HASH --output or-pilot-001-summary.json
```

全armがCOMPUTEDの場合のみ、既存の対応付き2×2表・差を算出。未完/失敗では比較null（exit 2）。部分armは試行済み行を保持し、残りを採点しない。raw stdoutの再採点と証拠束縛を既存paired validatorで確認。usageは成功transportの報告値であり、失敗通信の使用量・HTTP原本・課金明細の完全監査ではない。各armの日付が言語と交絡し、順序・説明言語・tokenizer・モデル事前知識・サーバー更新の影響は未統制。形式適合性とcanonical意味復元は別。実験は有限集合の記述統計のみ、正式C1/C3/CVL/認証には使わない。CIは模擬HTTPS/サブプロセスの単体試験に加え、テスト専用HTTPS差替えで実子adapter CLIを起動する結合試験（48件正常・429/非zero料金即停止）を行う。外部API・実モデルを呼ばない。

### 外部送信境界と診断監査

run-armの明示同意はライブラリ入口・子adapterへ伝搬する。子adapterとdecodeの送信直前に固定armの仕様・表現・request全体が凍結コーパスの正確な組に含まれることを検査する。直接adapter CLIは内部診断用の単発送信であり、`--language`と`--ack-public-cloud`が必須。studyの日次枠・marker管理を行わないため実験にはrun-armを使うこと。成功診断は子stderrの正規化バイト列の長さ・SHA-256、HTTP 200、reason/status/finish、ゼロ料金と使用量を照合する。非zero料金の数値報告が得られた場合は失敗診断に記録する。子診断不正・欠落なら次のリクエスト前に停止し、未検証reportを保存する。親タイムアウト・起動失敗のstderr原本は検証不能。試行後のbundle改変も未検証reportとして保全し、比較に使わない。既存local経路の既定は不変。
