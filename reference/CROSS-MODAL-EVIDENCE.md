# 形式的なモダリティ互換性と音声エコシステム性能の分離

CROSS-MODAL-EVIDENCE/0.1.0。Refs #14 #77 #97 #98。先行契約 3fba6f5、blob 06e149b7e93bfb2d0e255b61ec041449356ad764。3.9.0-rc.3 §5、§11、§11A、§21の既存定義に基づく非規範の合成診断。正式規格・calibration・認証・CLQIは変更しない。

## 証拠の意味

| 証拠 | 測定するもの | 測定しないもの |
|---|---|---|
| X1 | TとΦの共通構造・gold CMRへの一致 | 発声・聴取、TTS/ASRの品質 |
| X2 | T↔Φ往復における意味保存 | 実音響下の意味復元 |
| X3 | T→AおよびA→Tの実行における意味忠実度 | 言語仕様だけの不変な性質 |

T=canonical text、Φ=canonical phonological surface、A=実音響。T↔Φはformal、Aを含む経路はempirical。形式的な可逆性・CV記号の一意分節性・記号置換訂正から実際の発音・聴取・音声変換成功を推定しない。逆に音声システムの成功によって形式的な曖昧性を免除しない。既存X3のRequired条件は保持する。

## 合成例（実測値ではない）

固定16項目、1つの仮想S-AA cell、方向ごとに16分母。X1の2成分、X2の2方向は各16件の仮想カウント。X3は各方向のbinary exact semantic recoveryを幾何平均した説明値。実際の音響・モデル出力・CMRは一切取得していない。候補言語の実績でもない。

| 仮想ケース | X1 | X2 | X3旧 | X3新 | 解釈 |
|---|---:|---:|---:|---:|---|
| 形式良好・エコシステム不足 | 1 | 1 | 0.25 | 0.50 | 仕様を変えず変換システムで性能差が生じ得る |
| 形式不十分・変換支援が良好 | 0.5 | 0.5 | 0.75 | 1 | 支援された音声変換成功が形式の完全性を保証しない |

後者は異なる形式/経験的変換手順を持つ仮想例であり、同一の欠陥ある形式変換だけで完全な音声復元が可能だと主張しない。文字一致診断はA→Tで0.25に固定した仮想値であり、意味同値の別表層や正規化をliteral failureと区別する。X3を文字一致率で置換しない。

## Temporal Stability と比較可能性

snapshotに言語version、benchmark/gold ID、channel、音響条件、speaker/listenerのfamily/provider/model/version/settings ID、評価日を別々に記録する。合成診断では架空IDだけを受け付ける。言語version・benchmark/gold・channel・音響条件・形式カウント・両family/providerが一致し、日付が昇順の場合だけ比較する。実験ではさらにLEU、音声原本/刺激生成、評価者/人口、設定実体、項目対応、反復、依存構造を固定・記録することが必要。複数変更の効果を一つのモデル更新の因果効果とは呼ばない。

各方向の全16項目で正解/不正解/欠測を保持する。欠測はunknownであり0点に代入しない。両方向の全観測が揃わなければX3説明値を未算出とする。各時点の欠測範囲は[k/16,(k+m)/16]。対応する各項目の前後差を、前時点・後時点の可能値の差から求めて集計。共同観測項目の改善・悪化・不変と非共同観測数も別掲する。方向をプールしない。前後が完全な場合に限りX3差と2時点の母分散 (q_after−q_before)^2/4 を記述する。これは§21のTemporal Stabilityの説明例であり、時系列安定性の保証、CI、母集団推定、認証値ではない。

実測計画ではS-AAだけでなく用途に応じたRequired channel・speaker/listener population・音響条件・独立familyを事前登録。異なるfamily/providerを本診断でdriftとして混ぜない。複数familyの比較は別の条件付き比較とする。実際の音声合成・聴取・ASR・人間転記、意味gold、採点、失敗/欠測、評価日、モデル実体、同意、費用を記録する。必要coverage不足は明示し、単一cellをCR-S/IL-A認証とみなさない。

## 二重計上と報告境界

報告拡張案として intrinsic_formal と ecosystem を別フィールドとし、後者には方向・cell・日時・モデル実体、前者には形式仕様・変換規則・benchmarkを対応付ける。現行§24のX1/X2/X3 raw fieldを置き換えない。P3との共有試行率・相関・X3除外sensitivityを既存規定通り別報告し、X4の時間・補助発話・手修正・計算費はC3/H2/M1との重複除外なしにscore化しない。今回の合成診断ではoverlapはNOT-MEASURED、統合score/CLQIはNOT-ASSESSED。

```sh
PYTHONPATH=reference:. python -B -m sfm_avle_ref.cross_modal_evidence
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_cross_modal_evidence.py -v
```

親規格と固定契約、方向・分母・欠測、対照snapshotの同一scope、架空identity、意味/文字一致の分離を回帰検査する。合成例の既知計算値はテストに固定する。NOT-RUN、承認音声trial 0、provider・予算未登録。ローカルPython未実行、CIと独立査読待ち。#14の規範統合・表示実装、#77第5、#97/#98実証は未完了。
