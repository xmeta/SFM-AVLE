# Phase I 別実行環境 E1（非規範・起動禁止ドラフト）

## 確定した否定的証拠

0.4.0のCPU条件の停止原本と、その後の固定3×300秒GET-only診断は不変。後者は0/3 READY、HTTP503 283回、bind全成功、第三試行cleanup-owned TimeoutExpired、exit2。
全試行で限定log markerはloading modelを観測、model loaded/load_tensors/OOMを観測しなかった。503は準備未完了を示すが、原因の確定にはならない。
最後のRSSは1207328/1894920/2043704 KiB、physical read_bytesは1111896064/687865856/136380416。
CPU system ticks 29427/29662/28400に対しuser ticks 243/249/1259、WSL CPU/I/O/メモリPSI圧力あり。
メモリ残量約4.6GiB以上、owned swap 0で、単純なswap枯渇とは断定できない。cache状態、並行負荷、ローダ内部状態が不明である。
生log、個別プロセス情報、ローカルパスは公開しない。失敗記録のmetadataは#98に記載済み。

## 読み取り観測（2026-12-04 JST）

Windows/WSL双方からRTX 2070 SUPER 8192 MiBを検出。WSL compute capability 7.5、driver 610.88、/dev/dxg存在。
Windows空きVRAM 3914 MiB、WSL側別時点3949 MiB。Windows空き物理メモリ5602260 KiB、WSL MemAvailable 4595520 KiB。
モデルは約2104932768 bytes、Linux ext4に所在し、リポジトリ側のWindows共有filesystemは9p。
これらは単発の非起動観測であり、同時点の全資源の保証、GPUライブラリの動作証明、安定したGPUロードを意味しない。

## 代替案と選定

| 条件 | 利点 | 未保証・欠点 |
|---|---|---|
| 旧CPU・現行環境 | 過去の条件と同一 | 3/3未達、再試行しない |
| WSL・同一モデル・CUDA全層配置 E1 | 既存ext4配置、同一GGUFとwireを維持、推論計算のGPU化 | 起動改善は未証明、CUDA依存/driver/device同一性とVRAM・host余裕要確認 |
| WSL・部分GPU配置 | VRAM要求を抑えられる可能性 | CPU/WSL負荷残存、転送/数値/性能差、別固定条件 |
| Windows native CUDA | WSL固有経路を回避する比較案 | 新しいbinary/DLL、モデル配置・ストレージ・driverの証拠、別契約が必要 |
| 別load-mode none | mmap/page fault仮説を切り分ける比較案 | ロード・メモリ消費が変化、別契約 |

E1は最初に検討する候補であり、選抜実測結果ではない。現行モデルをコピーせずLinux ext4を使う。既存CPU runtime manifestにはCUDAライブラリのpinがあるが、それだけでGPU実行可能とみなさない。
同じserver binaryを候補とする場合も、CUDA device enumeration、全ロード依存関係・driver・CUDA backendと実体hashを別manifestに固定する。違うbinaryを使うなら別pin。
候補flagは旧argsのdevice none→CUDA0、gpu-layers 0→all、split-mode none、load-mode mmap、cache-type-k/v f16。fit offを維持し自動縮小しない。CUDA0の実在は要確認。
出典: [llama.cpp b12774 server README](https://github.com/ggml-org/llama.cpp/blob/b12774/tools/server/README.md) のdevice/gpu-layers/split-mode/fit/load-mode/cache-type-k/v、health、apply-template、tokenizeの記述。ローカルbinaryでの実動作は未確認。

## 独立診断契約

`PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_information_gpu_environment prepare --output gpu-e1-check.json` が180要求wire digest列と同一モデル、候補args、資源制約、旧診断pinを含む新しいドラフトを生成する。`local_information_gpu_e1_draft.json` とexact bytesを照合できる。現行CPU runnerを変更したGPU実行版ではない。
初期空きVRAM>=5120 MiB、WSL available>=4096 MiB、Windows available>=6144 MiB、実行中のVRAM余裕>=1024 MiB、全体VRAM消費増加<=4096 MiB、WSL余裕>=1536 MiB、host余裕>=2048 MiBを暫定工学的ゲートとする。実証された十分条件ではない。単発の観測ではVRAM/host初期ゲート未達。
3/3 READY within300秒、alias一致、全層offload確認、所有プロセス終了を要求。GET /health・GET /v1/modelsのみ、評価POST0。初回失敗・資源制約違反・終了未確認で後続起動停止。旧CPU試行の基準を変更しない。
総GPUメモリ差分は所有processに帰属できないので保守的な停止指標に限る。未取得・競合時に推測で資源を補完しない。
offline classifierと合成driverによる診断controllerで、成功、timeout、資源不足、終了未確認を検証する。実機用live adapterは未実装・未承認。実機診断前に別実装・独立査読・個別承認、固定runtime・driver pin、非干渉な資源監視、有限cleanup・独立した原本ディレクトリが必要。合成controllerから実機起動はできない。
実際の起動、設定変更、WSL再起動、モデル推論、外部APIは行わない。

## contextと正式180要求のゲート

既存vocab-only暫定最大2165/4096（180要求）について、wireが不変でも実サーバーテンプレートと同値とはみなさない。
固定runtimeの実装を確認し、別承認された非生成preflightで /apply-template と /tokenize の対応を全180件に対して照合する案とする。これらはPOSTであり、今回のGET-only診断に含めない。実際の chat/completions が使うtemplate・special-token処理、grammar/free差、実context値の一致まで立証し、全件prompt+completion<=4096を要求する。未証明なら実測禁止。
E1の構成が成立しても旧CPU条件との直接的な速度・意味性能比較はできない。新規runtime identity、固定plan/manifest、予算、停止条件、#95/#98、正式事前登録、metasquare-jpによる独立事前承認、CI、個別180評価POST承認を全て要求する。
0.5.0の既存候補・gold・wire・順序・意味忠実度制約を変更しない。合成や予定費用はモデル実測でない。CVL-3/独立CVL-4は未達。
