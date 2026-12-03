# X-ECOSYSTEM-DRIFT/0.1.0 — 複数時点の条件付き変動診断

Refs #14 #77 #97 #98。先行契約 358ab05、blob d3fe440dfca53bfe00dbcdcba9da6f51422be979。#132 HEAD 976ec2e、CI 47118794329 全10job成功・両Python304テスト・9回帰成功・再査読APPROVE相当、merge 432db5a。3.8.0基底採点・認証、rc.3、既存固定契約を変更しない。非規範の開発用診断。

## 比較対象と計算

#132 の base/source/annex 原本3ファイルを時点ごとに再検証する。比較宣言のschema、比較種別、measurement_protocol_sha256、厳密な昇順の日付と方向別役割の宣言を保持し、入力に対して日付・role map完全一致を検査する。宣言のhashは事前登録の真正性・実際の測定手順や個別item対応の証明ではない。

限定adapterに合わせてRequired channelごとに1スロット。source profile全体、基底calibrationとその照合状態、sourceとbaseに明示したLEU、形式証拠とprotocol/gold/coverage、channel/direction、音響条件、方向別benchmark/gold/procedure/uncertainty/予定分母を固定する。測定protocol digestはitem対応、sampling、重み、fidelity、資源、repairを含む固定宣言の参照とする。原本実体を解決しない。procedure hashには測定手順を記録し、実行モデルのidentityは別fieldとすること。実際の測定手順を変えた場合は本限定診断の比較外。

各snapshotの同じchannelにおいて両方向のhuman populationまたはAI provider/model/family/versionを同一とする。方向固有settings hashの相違は許す。human roleの設定を含むidentityは時点間で固定する。AI version UNKNOWNの時点がある場合は、version driftを同定せずNOT-COMPARABLEにする。AI roleのない比較も本診断外。

各時点の全組合せ（K(K-1)/2）を検査。対応するAI roleのprovider/familyのいずれかが異なる対はECOSYSTEM-COMPOSITION-CHANGE、それ以外はWITHIN-FAMILY-DRIFT。後者には同じ宣言モデルでの反復も含み、version変更の因果効果を意味しない。全対が宣言した同一種別であることを要求する。A→B→Aのように隣接対は構成変更でも非隣接対は同系列となる場合、混合trajectoryとして全体の診断値を算出しない。これは意図的に厳しい限定条件で、一般の構成変動時系列の評価法を排除する規範ではない。

条件の不一致はNOT-COMPARABLE、条件が一致しても欠測があればINCOMPLETE。原本の構造・hash・宣言との不一致はエラー。いずれも欠測/比較不能を0に補完しない。完全で宣言上比較可能な場合のみDESCRIPTIVE-ONLYとして既存X3のq系列を用いる。時点等重み平均、母分散 sum((q_t-mean)^2)/K、末時点−初時点、方向とcell別の系列を報告。基底X3の等重み幾何平均を変更しない。各方向の値からcell qを表示用に解決するだけで新採点しない。K=3の.25,.5,.75は平均.5、分散1/24、末初差.5。K=2の.25,.5は分散1/64。時点等重みの記述であり、時間積分、統計的不確実性、因果効果ではない。

## 実行

比較宣言の例（rolesの中身は#132のslot/directionごとのspeaker/listener objectそのもの、以下は説明用の未充足例）。

```json
{
  "schema": "X-ECOSYSTEM-DRIFT/0.1.0",
  "comparison_type": "WITHIN-FAMILY-DRIFT",
  "measurement_protocol_sha256": "<SHA256>",
  "snapshots": [
    {"date": "2000-01-01", "roles": {"S-AA": {"T->A": {}, "A->T": {}}}},
    {"date": "2000-01-02", "roles": {"S-AA": {"T->A": {}, "A->T": {}}}}
  ]
}
```

実際には各方向のspeaker/listenerの完全なidentityを宣言する。実行可能な合成例は test_x_ecosystem_drift.py。検証済みviewの任意JSONを受け取らず原本3点から再検証する。

```sh
PYTHONPATH=reference python -B -m sfm_avle_ref.x_ecosystem_drift comparison.json base1.json source1.json annex1.json base2.json source2.json annex2.json
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_x_ecosystem_drift.py -v
```

## 検証範囲

6回帰は合成入力のみ。既存score_evaluation、scored_to_report_input、generate_minimum_report全体を使用する経路、3時点の母分散、2時点構成変更、A→B→Aの全対検査、条件差/役割差、方向固有設定、UNKNOWN/欠測、human role変動、宣言とhash、契約変更を検査する。参照実装は宣言の整合と算術の診断であり、原本真正性、事前登録、実際の個別item対応、校正artifact解決、family独立性、標本推論を認証しない。各snapshotの既存annex viewを保持する。COMPLETEは予定分母の完全性のみ。#132単一snapshot adapterの一般的な方向identity検証・population cell拡張、正式schema/renderer、X3除外感度、規範統合は別途必要。既存P3/C3/H2/M1の重複防止を変更しない。

実音声・AI・人間実験、API、費用なし。ローカルPython未実行、CI・独立査読待ち。#14の7受入は未チェックのまま、#77第5/#97/#98、#95阻害、#102実schedule確認待ちを維持する。
