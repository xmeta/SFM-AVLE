# Decider 表現なし対照実験 001

[事前登録](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7220353520)・[実測結果](https://github.com/xmeta/SFM-AVLE/issues/45#issuecomment-7220420941)。
元参照 5eeb6467a4122909a63d05f608c448c783b6c938、plan SHA 06495278e9ef0e5bb281e5fe738a673ea954a0ef5f18b52d74d7382099686ff2。
親pilotの規則・質問・候補を維持し表現を固定欠落markerへ置換。各言語3反復、計9 requests/72実質問回答、各応答を同じ12 goldへ照合。2026-11-27T14:07:26.191542Z開始、14:08:55.036216Z最終観測。全9 HTTP200/SCORED、driver exit0、122.14秒。全API報告cost0。開始直前無料枠593（予約/独立請求保証ではない）。

| arm | 要素照合 | 全一致照合 | Brier | input/output tokens |
|---|---:|---:|---:|---:|
| en |120/288|0/36|0.6248202925324787|1719/24|
| ja |120/288|0/36|0.6095395072643215|1740/24|
| mini |120/288|0/36|0.5948291072759456|1671/24|

全armで同率なし、各3反復の選択vectorは1種類。40/96は均衡したgoldに対する固定vectorの算術的結果であり識別能力の測定ではない。均等確率Brier=7/12、全armでこれより大きい。miniは今回の条件で最も近いが独立校正性能・言語優位性は示さない。108 gold照合・864要素照合は独立観測数でない。親pilotと別scope、時間差・強制選択・欠落markerの影響あり、因果効果なし。正式C1/C3/CVL/認証なし。

plan/resultsの21原本と派生offline-auditを区別。全hashをindexに記録。秘密の完全一致/hex検査を行ったが包括的監査ではない。元参照の別clean checkoutから、APIキー不要のオフライン再検証:

    PYTHONPATH=reference python -B -m sfm_avle_ref.choice_no_surface summarize --plan "$ARCHIVE/or-decider-no-surface-001-plan.json" --pin 06495278e9ef0e5bb281e5fe738a673ea954a0ef5f18b52d74d7382099686ff2 --output "$ARCHIVE/or-decider-no-surface-001.results"

ARCHIVEは本ディレクトリの絶対パス。期待snapshot a7bba92cbdd458674e62984cd8b8897fc4115c30291fa83dcec6dddf7d52b978、保存offline-audit.jsonとJSON値一致。追加実モデル呼出なし。
