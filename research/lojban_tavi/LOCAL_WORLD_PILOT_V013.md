# 共通世界条件付き実モデル比較 0.1.3 — 公開開発実測

Refs #96 #97 #98。規範・CLQI・CVL・認証への効果 NONE。実行前HEAD `cfd024595cb6e9b766787d4f16a615a87322d937`、独立承認 [6176150520](https://github.com/xmeta/SFM-AVLE/pull/146#pullrequestreview-6176150520)、[CI 47176214017](https://github.com/xmeta/SFM-AVLE/actions/runs/47176214017) 成功。登録 [#96](https://github.com/xmeta/SFM-AVLE/issues/96#issuecomment-7388469677)。

## 失敗履歴・方法

0.1.1は45秒で停止、0/9。#145に原本を保持。別GET-only診断は53.092秒でLoading model、58.095秒でready/モデルID一致（タイマーは再hashを含む）。ディスク待ちを観測したが根本原因は未確定。0.1.2はHTTP関数名の衝突でHTTP以前に例外終了、0/9、end/summaryなし。失敗記録を別ファイルに保持。0.1.3は名前衝突を修正し実HTTP回帰を追加、同一モデル・実行設定・予算120/90/420秒・課題/順序/採点を維持。旧計画pin `1a106de3b5db32116788bd8956256ed61bc7a047a6ed6be6a86c702e8f351d43`、新manifest pin `b64b823a7fb304f841c5e18ebbd63873143d9cd8c9648ab7e8d84b186708b50b`。Qwen2.5-3B-Instruct Q4_K_M、llama.cpp b12774、CPU8 threads、Linux/WSL Python 3.12.3、既存資源・loopbackのみ、外部API課金なし。モデル/サーバ/39同梱ライブラリpath digest照合成功。全OS依存閉包とモデル来歴の独立実証なし。

## 結果

2026-12-03 18:43:45 UTC開始、18:47:02 UTC終了。196.817秒、exit 0、HTTP 200 9/9、全9応答有効、欠測0、全9条件各5/8（45/72、62.5%）。gold FFTFTTFT、全応答 TFTFTFTT。各条件の識別対4組のうち両端正解はdirectionのみ（1/4）、negation/scope/predicateは不成立。計画にない有意差検定・信頼区間・Brierは算出しない。8セルは共通かつ一バッチ/候補であり72独立標本ではない。

| 表現 | 正解/8 | 表層UTF-8 bytes | 規則UTF-8 bytes | wire bytes | 総tokens | HTTP秒 |
|---|---:|---:|---:|---:|---:|---:|
| en | 5/8 | 534 | 189 | 2676 | 920 | 18.490 |
| scope-4 | 5/8 | 64 | 326 | 2343 | 857 | 10.710 |
| ja | 5/8 | 756 | 374 | 3083 | 1019 | 14.165 |
| tavi | 5/8 | 241 | 288 | 2482 | 883 | 39.976 |
| ast | 5/8 | 1560 | 398 | 4247 | 1271 | 20.025 |
| mini | 5/8 | 204 | 238 | 2395 | 874 | 12.029 |
| scope-2 | 5/8 | 32 | 242 | 2227 | 834 | 10.760 |
| lojban | 5/8 | 658 | 476 | 3087 | 1084 | 20.447 |
| scope-3 | 5/8 | 48 | 316 | 2317 | 847 | 37.125 |

表層は意味表現のみ、規則は説明部分、wireは共通指示・課題などを含む実送信JSON bytes、総tokensはサーバ報告値。キャッシュ報告は初回0、後続147 tokens、順序・負荷・キャッシュを統制していない時間は診断のみ。Scope-2の表層32B、英語534Bに対して94.0%少ないが、wire 2227B対2676Bは16.8%減、総tokens834対920は9.35%減。表層圧縮を総費用圧縮と同一視しない。

事前固定の8/8制約付きfrontは空、NO-FEASIBLE-ARM。記述的frontはScope-2のみ（正解数同じ、表層・token両最小）。完全忠実度を満たす候補なし。全候補の同一誤答は識別力不足の観測であり、等価性・言語独立性・因果的言語効果の証明ではない。モデルが入力表現を理解したか、共通課題部分に依存したかは未確定。候補設計変更の根拠には不十分。固定された形式的下界・#142理論front・#144 gold照合を本実測と混同しない。

## 再計算

同じLF原本を持つcheckoutから（モデル不要、通信なし）:

```sh
PYTHONPATH=reference:. python -B -m research.lojban_tavi.local_world_pilot_v013 replay \\
  --output research/lojban_tavi/local_world_pilot_v013_evidence \\
  --manifest-pin b64b823a7fb304f841c5e18ebbd63873143d9cd8c9648ab7e8d84b186708b50b \\
  --omit models.json --omit server-local.log \\
  $(printf -- '--omit health-%05d.json ' $(seq 1 24))
```

公開ディレクトリの32ファイルは原本UTF-8 bytes（response、attempt、wire、plan、manifest、start/end/summary）を保持。ローカル全58原本は未改変。health 24、models、server-local.logは公開範囲の最小化と非公開path回避のため省略、endのdigestは保持。公開replayはPARTIAL-ORIGINALS-NOT-VERIFIED、全原本replayはALL-LISTED-DIGESTS-MATCHで、採点・front一致を実機で確認。公開再計算は推論の独立再実行ではない。原本summary内の全原本検証状態は当時の記録であり公開subsetの検証状態ではない。

## 次の研究

公開開発段階で課題順と真偽配置を均衡化し、対照世界・非識別対照・単一項目 vs batchを事前固定した別試験を設計する。意味復号→世界推論を分離し、短いScope符号と構成的Tavi/Mini、自然言語、ロジバン、ASTを同一の説明資源条件で比較。未知概念・対話修復・習得曲線は現試験から未測定。選択後の未知課題、別モデル群、外的妥当性の対象標本、人間/音声、別主体・実装による独立確認を必要とする。#95の原本確認、#96正式256要求は別の未達条件。今回のpilotをその代用としない。
