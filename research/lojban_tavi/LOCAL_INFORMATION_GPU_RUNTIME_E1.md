# E1 GPU runtime 構築・診断・実験接続（実行禁止の研究版）

非規範、PUBLIC-DEVELOPMENT。0.5.0研究実装を統合したmain 1eca66899955a921917c1d82050ccfaf105eee8eを親とする。
旧CPU版0.4.0、CPU GET-only 0/3 READY、HTTP503 283回、第三試行cleanup timeoutは不変。E1の実機診断・評価は未承認。

## 選択した方式

旧backendのNEEDEDはCUDA12系列。システムloader cacheの13系列を置換しない。今回は再ビルドではなく、既にローカルに存在した同じ公式releaseの二つのアーカイブを使用する。

- llama.cpp b12774 / source commit `171527522610996f5f0acf12334e185156ca8f44`。
- server archive: 220356732 bytes / SHA-256 `0b21de91989e04e7cca05a320b1c075046ce427b59256ba51038df61e52bd5fe`。
- cudart archive: 594377009 bytes / SHA-256 `b8fd3ce0bf1a3f437bcd2b2df81e635828d58f3c9f0606faddbe813d56589590`。
- [公式release](https://github.com/ggml-org/llama.cpp/releases/tag/b12774) のasset metadataに基づくpin。
- [固定release workflow](https://github.com/ggml-org/llama.cpp/blob/171527522610996f5f0acf12334e185156ca8f44/.github/workflows/release.yml#L330-L453) のx64 CUDA12.8.2 Ubuntu24.04 container、GGML_BACKEND_DL=ON、GGML_NATIVE=OFF、GGML_CPU_ALL_VARIANTS=ON、GGML_CUDA=ON、GGML_CUDA_NCCL=OFF、CCCL v3.4.3、RPATH ORIGIN。これは公開レシピであり、実ビルドlog・exact compiler・コンテナdigestの独立証明ではない。

RTX2070 SUPER CC7.5、nvcc13.2.78のsm_75対応は既に確認済み。ただしCMake/ninjaはPATH上にない。CUDA13.2再ビルドは新binary identityとbuild dependencies、より大きい資源を要するため今回は選択しない。公式releaseの全archの実binary対応・実機GPU offloadは未証明。
同じモデルSHA-256 `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d`、server pin `17b3abe5f9c5ef08cda41734faa7edf5a2d806bd91cd24ccfd1f99e07a87302a` を要求する。

## 隔離構築と非推論検証

リポジトリrootから次のCLIを用いる（入力は操作者が準備したlocal-only path、outputは未存在のLinux ext4隔離先）。

```sh
PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_information_gpu_runtime \
  --archive-dir local-assets --model local-assets/model.gguf --output e1-isolated
```

実装はarchive全体のdigest/size、model全体のdigest/size、選択した公式serverと旧39 library pinsを検証し、必要な3 CUDA libraryを隔離先に展開する。archive内aliasは同一bytesのregular fileとしてコピーし、path traversal・重複・未知member・容量超過を拒否する。既存領域・システムライブラリを上書きしない。
固定プロセス環境はPATHの標準system directories、LANG=C.UTF-8、LD_LIBRARY_PATHを隔離runtimeとWSL driver directoryだけに制限する。
既知の公式ELFに対してlddを用い、serverおよび各unique backendの依存解決・SHA-256・sizeを記録する。生stdout/stderrはprivate-staticに隔離し、公開しない。
lddは初期化・実device enumeration・GPU kernel実行・全層offload・dynamically loaded driver componentの完全保証ではない。
隔離構築の実行は最大600秒、低CPU/I/O優先度のローカル処理とした。期限超過・失敗原本を保持し、成功で置換しない。

実行r1は外部timeoutでexit124、stdout/stderrなし、完全manifestなし。所有処理の限定観測でarchive検査からGGUFハッシュ工程へ進んだことを確認したが、model digest完了は確認できなかった。根本原因は未確定。後続版は個別検証checkpointとSIGTERM時の失敗原本を保存する。
既存展開済み候補を直接調べた別の非推論lddはserverとCUDA backendともexit0、missingなし。これは旧ディレクトリを変更せず二つの探索先を指定した結果であり、完全な隔離構築の成功とは異なる。
別の限定staging経路を用意した。`--stage-server-dir` と `--stage-cuda-dir` の指定で既存展開済み候補を別outputへコピーし旧40 pin（server+39 libraries）を照合、新3 libraryと依存closureを検査する。モデル完全再検証・archive-to-CUDA-member provenanceを省くため、成功しても部分manifestのみで正式runtime gateを通さない。全構築r1を上書きしない。stageの固定監督期限は300秒。

## 実機用診断adapter（現版起動禁止）

`local_information_gpu_live.py` はruntime identity検証、WSL/GPU/host資源の読み取り、CPU/I/O/memory PSI、所有processとlistener inodeの確認、GET health/modelsだけ、絶対HTTP期限、raw local originals、所有leader TERM/KILL有限待ち、原本inventoryを備える。
現版は `LIVE_EXECUTION_READY=False`、`diagnose()` と実spawnは拒否する。承認文字列を渡すだけでは解除しない。
別レビュー済みactivation contractが必要。固定3試行、各300秒、3/3 READY、alias一致・全層offload markerの意味確認・cleanup成立、初回失敗で停止。保守的資源下限は旧E1提案を維持する。同期した持続資源の保証ではない。
今回の読み取りprobeでは8192 MiB GPUの空き4056 MiB、host available 2154 MiB、WSL available 4602 MiB、CPU/I/O/memory PSI avg10=2.45/10.94/0.57%、対象listener 0。約3.09秒の順次観測であり、VRAM/host初期ゲート未達。

## GPU評価契約

`MATCHED-WORLD-LOCAL-INFORMATION-GPU-E1/0.1.0` は0.5.0の全180要求をexact保持、旧144とmasked36を分離する。
候補全9、生成上限5760、wire442066 B、context4096、提案request90秒/total3600秒、readiness deadlineは正式登録までnull、no retry。
GPU版は新環境・新契約でありCPU実測の再現を主張しない。CPUのgold・採点・frontを変更しない。
`local_information_gpu_contract.py` はplan、manifest、180行のcontext evidence templateを生成する。

```sh
PYTHONPATH=reference:. python3 -B -m research.lojban_tavi.local_information_gpu_contract --output gpu-contract.json
```

静的検証済みmanifestを利用する場合は `--runtime e1-isolated/static-manifest.json` を指定。runtimeの実機identity・起動・server template同値性は別ゲートである。
現時点の `local_information_gpu_contract_lock.json` はruntime未登録、plan/manifest/context exact digest・bytes、180 wire digest列を固定する。未登録の候補であり事前登録ではない。
vocab-only暫定最大2165 tokensを正式contextの証明としない。180行すべてで実際のserver template・tokenizer・特殊token・grammar/free処理と出力capを確認する非生成preflightは別途承認を要する。現時点のcontext行は未測定null。
`local_information_gpu_replay.py` は合成原本のみfull/limited replayと公開mappingを検証する。公開対象は明示allowlist・exact bytes・SHA-256・Git blob SHA-1・size、補助health/models/logは非公開。現版のOBSERVED公開は禁止する。実測原本の捏造は禁止。
実際のGPU評価runnerを有効化していない。正式登録、独立事前承認、CI、#95/#98、個別180 POST承認は別々に成立させる。
run_status NOT-RUN、両front INCOMPLETE/null。人間・音声・未知概念・学習・誤り耐性・外的妥当性未測定、候補言語変更なし、CVL-3/独立CVL-4未達。
