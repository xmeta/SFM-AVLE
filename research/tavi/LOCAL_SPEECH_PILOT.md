# Scope-4 ローカル音声パイロット実行案

TAVI-SCOPE-LOCAL-SPEECH-PILOT/0.1.0。Refs #77 #14 #97 #98。先行契約89d5011、blob 45488d251d5f1e1c373feff32e01e6773570aa2f。#128 HEAD 9adf51d、CI 47059335490 成功後の実証準備。公開開発用、非規範、音声試行承認0。今回、符号・復号器の追加最適化は行わない。

## 目的と範囲

Scope-4の全32意味を、実際の音響波形を経由させる単一S-AA直接デジタルclean cellの予備試験。32試行、5復号器は同一ASR出力を共有するので160個の復号結果を独立音声試行と数えない。1回の発話に対する方式差を比較する。人間の発話・聴取、候補言語間の優劣、独立family一般化、双方向X3、正式P3は対象外。LIMITED-MODEL-COVERAGE。モデルの学習データと公開課題との独立性は確認していない。

- Speaker: eSpeak NG、es voice、速度175、pitch50、amplitude100、gap0。Tavi正準ASCII一語をそのまま読ませる。対象IPAに合わせるための強制置換や手修正はしない。スペイン語の読み規則による発音差を含むエコシステム診断でありTaviの規範音韻の実現を保証しない。別コマンドのIPA診断も実音響の正解ではない。
- Listener: [facebook/wav2vec2-xlsr-53-espeak-cv-ft](https://huggingface.co/facebook/wav2vec2-xlsr-53-espeak-cv-ft/tree/2c733782da5604684829819a5eb744c193fe9398)、revision 2c733782da5604684829819a5eb744c193fe9398。モデルカードは多言語音素認識・16kHz入力を記載。実際の人工言語への性能は未知。CPU、eval、greedy CTC。モデルには音声のみを入力し、目標語・意味・期待長・符号辞書を渡さない。
- 実装参照: [eSpeak NG CLI manual](https://github.com/espeak-ng/espeak-ng/blob/master/src/speak-ng.1.ronn) のvoice/速度/音量/IPA/WAV/data pathオプション。参照日2026-12-03。ライブラリ・モデルは実行環境の正確な版とファイルhashを別途固定する。今回、実モデル語彙の全内容を取得・検査していない。preflightでID範囲・blank・登録音素の直接収録を確認する。登録10音素が全てblank以外のIDとして存在しなければpreflightを拒否する。別の語彙や近似置換を使う場合は実行前に別契約で登録し、事後的な補正はしない。

## データと処理

stimuli.json（ID・正準表記）とgold.json（IPA列・意味）を分離し個別hash。公開seedのSHA256順、刺激IDは#125/#128と一致。盲検・未知課題ではない。音声生成側は刺激表記のみ、認識側は波形のみ、復号側は受信トークンと既知Scope-4規則のみ。意味は後段採点で使用する。

原WAVはmono signed16 PCM。frame数/Hzから秒を測る。32768で正規化して固定のresample_poly（16kHz）を通し、float32の波形入力とfeature extractor後のモデル入力テンソルを別保存する。無音削除・フィルタ・denoise・強制アラインメントなし。frame argmax ID列を隣接同一ID collapseしてからblankのみ除去。空出力は観測済み拒否、未知/複数文字のtokenは文字単位に分割せずそのまま保持する。規定外は共通拒否となり、失敗/未取得とは区別する。語彙が想定と異なる場合に後付け補正しない。

原WAV、IPA診断、捕捉stdout/stderr、resampled/model-input bytesとhash（全入力tensorのdtype・shapeを含む）、frame/collapsed ID、認識token、各試行status、TTS/ASR経過時間、全32分母を保存する。1試行1回、TTS/ASR各最大32回、IPA診断最大32回、再送なし。既知境界・形式共有、モデルロード時間、機器・依存資源、実運用の再送・学習費は別であり、TTS/ASR経過時間だけでC3/H2/M1を採点しない。TTS/IPA診断/ASRの失敗は欠測、例外stageを保持。IPA診断だけ失敗してもその試行はASRに進めない。subprocessの非零終了・timeoutでも捕捉済みstdout/stderr（存在するbytes）、returncode/timeout、経過時間を個別保存する。部分WAVがあればhashとサイズを保存する。resample/ASRの失敗時も経過時間を保持する。出力先をpreflight再検査・モデルロードより前に新規確保し、承認されたJSONのraw bytes・開始記録、再計算preflight、初期化時間と完了記録を別々に保存する。既存ディレクトリは再利用しない。捕捉可能な初期化失敗や中断はrun_status FAILED/STOPPED、未開始試行を含む32分母のsummaryを作成し例外を再送出する。OS強制終了・電源断・ディスク障害などでsummaryを保存できない場合も開始/保存済み個別記録を残す設計だが、全ファイルの永続性や復元を保証しない。再実行は自動で行わない。#128 replayを開発用診断として利用する。現replayは合成用で、実験原本の認証、内部例外と拒否の厳密分離、対比較の標本不確実性推定を提供しない。実測結果の正式受入は別査読と解析契約が必要。

## 実行手順（現在は承認前）

準備だけならPython標準ライブラリで実行できる。reference CIは実音声やモデルロードを行わない。

```sh
PYTHONPATH=reference:. python -B -m research.tavi.local_speech_pilot prepare /tmp/scope-speech-plan
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_local_speech_pilot.py -v
```

実測する場合は別途承認を得て、信頼できるeSpeak NGの実行ファイルとdata directory、公式の上記revisionのローカルsnapshot、Python環境（torch>=2.6、transformers、numpy、scipy）を事前準備する。本実装はダウンロード・インストールを行わない。公式snapshotの出所はoperatorの申告であり、ディレクトリ名やhashだけで公式由来を認証しない。特にpickle形式の重みを含む場合は信頼できる配布元のみ使用し、最新の安全な実行環境を確認する。依存ライブラリ全体の完全な再現性やネットワーク隔離を保証しないため、実測時はOS側で通信を遮断し、CPU/ディスク容量・所要時間・出力先を別途承認する。音声認識のmodel filesは既存ローカルのものだけを読む。preflightはローカルhash/metadata検査とversion照会のみで、音声・推論なし。初回preflightは信頼済みのローカル資産を対象とする。実行時は再計算した静的項目（runner、実行ファイル、data、modelの全ファイルhash、契約、語彙、依存版、環境情報、刺激/gold、解決済みpath）と承認manifestの静的項目を、JSON型を含む正準表現で一致確認してからeSpeakの--versionを呼び、versionを含めた全項目を再照合する。不一致ならモデルの初期化や音声試行には進まない。静的検査でOSの環境情報取得を行うが、音声実行ファイルを起動したりモデルを読み込んで推論したりしない。この検査は承認済み資産の同時変更（TOCTOU）、不正なOS/依存ライブラリ、動的ライブラリの完全な同一性を防止・認証するものではない。実行中は資産を変更しない隔離された環境を使用する。runner変更後は旧preflightを再利用せず新しいmanifestを取得・承認する。runner source hashも承認対象。モデル初期化時にloading infoの欠落・不一致・error、feature extractorの16kHz、modelのvocab_size/blankを検査し、logit次元も確認する。未使用のcheckpoint keyはこの検査では拒否しない。

```sh
PYTHONPATH=reference:. python -B -m research.tavi.local_speech_pilot preflight --exe /path/to/espeak-ng --data /path/to/espeak-ng-data --model /path/to/snapshots/2c733782da5604684829819a5eb744c193fe9398 > preflight.json
sha256sum preflight.json
```

preflightを査読し、環境・原本保存・予算・実行承認を確定した後に限り、operatorが別の空の出力先と承認したdigestを指定してexecuteを呼ぶ。CLIの承認フラグはoperatorの明示確認であって同意の独立証明ではない。

```sh
PYTHONPATH=reference:. python -B -m research.tavi.local_speech_pilot execute /path/to/new-output --manifest preflight.json --approved-sha256 APPROVED_DIGEST --approve-local-run
```

原本・ローカルpath・エラー詳細は公開前に検査。保存済み原本は改変せず、公開版の由来とdigestを分離する。人の録音・個人情報は対象外。実装は未試験の外部依存を持ち、現時点でpreflight・推論・音声生成は未実行。初回査読（HEAD 2669020、CI 47061742246、各290テスト成功）でP2-1承認原本の再シリアライズとP2-2失敗原本/開始記録の不足を指摘された。修正では既存5件に加え、外部依存をmock化した32試行の正常・非零終了・timeout・IPA診断失敗・ASR失敗、非正準承認JSON原本一致、初期化失敗・出力衝突、停止の3回帰を追加した。合成mockの成功は実際のモデル/TTSの動作保証ではない。#129再査読（HEAD 1a8d97a、CI 47064013674、各293テスト、8回帰成功）では承認された静的資産の照合をversion照会より先にすることが推奨された。本修正で静的preflight分離と、合成ローカルファイルの実hash・変更されたexe/data/model、manifest型不一致、version不一致の対照、executeでの静的不一致時の全32未開始/失敗保存を検査する2回帰を追加する。実機では未検証。ローカルPython未実行、CI/独立査読待ち。#95の既存阻害維持、#77第5未達、規範/CLQI/認証不変。
