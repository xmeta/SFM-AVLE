# OpenRouter Decider 選択型予備実験 001

[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7218005067)・[開始記録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7218028731)。
元参照commit 08f9a8396e5afb123ed9d379082fcf495f10b288、plan pin fd419f2f23f3f112b02c41d524f2e3d3985e9f750253b2cef89225ebbc857c8c。
Decider v1.3 free、固定provider/model echo、12項目×3言語×8質問、言語順循環、10秒間隔、再試行なし。2026-11-27T12:15:16.350303Z開始、最終観測12:22:15.730591Z、driver exit0、459.01秒（起動等を含む）。
全36件HTTP200/SCORED、全288要素正解、各12/12全一致、同率・通信/契約障害なし。全3対応表both_match12、差0。全API報告cost0。開始直前の報告無料枠629。課金の独立監査・無料枠予約なし。

| 言語 | 要素正解 | 全一致 | mean question Brier | API報告input / output |
| --- | --- | --- | --- | --- |
| en | 96/96 | 12/12 | 2.6423916568473244e-06 | 7006 / 96 |
| mini | 96/96 | 12/12 | 4.8832591337986227e-08 | 6744 / 96 |
| ja | 96/96 | 12/12 | 4.107533397686326e-05 | 7098 / 96 |

候補提示ありの閉集合8要素のみ。全言語天井効果。部分集合は無作為標本でなく、全96件の性能・言語等価・一般言語理解・校正の妥当性を証明しない。Brierが小さいのは全正解条件における観測確率誤差であり、独立した校正性能の証明ではない。API報告tokensは共通質問、規則、表現等を含み表現単独の長さや内部計算量ではない。旧生成型Qwenとの直接精度差やアーキテクチャの因果効果を主張しない。

plan/resultsの75原本、先行の中立probe4原本（別試行）、派生offline auditと事後記述診断を区別。indexにSHA-256を保存。事後診断は得点変更なし。原本と応答hexのキー完全一致検査済み（包括的秘密監査ではない）。独立モデル同定・正解・課金監査なし。正式C1/C3/CVL/認証なし。

元参照の別clean checkoutからオフライン再検証（APIキー不要、推論なし）:

    PYTHONPATH=reference python -B -m sfm_avle_ref.choice_pilot summarize --plan "$ARCHIVE/or-decider-choice-pilot-001-plan.json" --pin fd419f2f23f3f112b02c41d524f2e3d3985e9f750253b2cef89225ebbc857c8c --output "$ARCHIVE/or-decider-choice-pilot-001.results"

ARCHIVEは本ディレクトリ絶対パス。期待exit0、snapshot 22c23941755ceb6d85060fccc37bde1dd5845488593320640a80b4cdf7197fdc、保存offline-audit.jsonとJSON値一致。先行probeの原本hashは別に照合する。
