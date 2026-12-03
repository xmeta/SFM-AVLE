# X-EVIDENCE-ANNEX/0.1.0 — 既存採点結果に結び付く付属レポート試作

Refs #14 #77 #97 #98。先行契約 cd25ad2、blob e130886adfb6796bc87bdf88593fc995909a2394。#131 HEAD ae5ee35、CI 47111476638 全10job成功、両Python各295テスト、査読承認後 merge fccfb63。規範発効前の開発用試作。現行rc.3、3.8.0のengine/report/scoring、#124の固定契約を変更しない。

## 実装上の具体的な問題と対応

現行 engine.py の score_metric は X1/X2/X3 のqを返すがdetailは空dictであり、report.py の scored_to_report_input はqとdetailを転記する。通常の採点結果だけではX1/X2の成分、X3の方向別入力を復元できない。既存reportの意味を変更したり未記録値を推測したりせず、**元の採点入力と基底reportの両原本**を別々にSHA256で拘束し、元の入力の成分と基底qの整合性を確認する。旧reportに対応するraw成分がある場合も照合する。SHA256は真正性・実際の採点への利用・由来を認証するものではない。

初回査読（HEAD 0869d8a、CI 47115988807 全10job成功・両Python各301テスト）でP2を2件指摘された。校正照合は次の規則とする。基底仕様§16のmodeはCANONICALまたはCUSTOMのみを受理する（MODIFIED等は未対応）。両原本のcalibration_id、calibration_equivalence_id、modeは必須かつ一致。canonical_manifest、budget_registry_id/path、certification_gate_policy_id/path、ai_certification_benchmark_policy_id/path、base_canonical_calibration_id、crosswalk_id、およびmanifest/budget/gate/AI policyのSHA256を個別に検査する。非nullのsource値がbaseに存在せず、または一致しなければ拒否する。hashは小文字16進64桁、その他は識別文字列として型検査。両原本で一致した値はMATCHED、sourceが欠落/nullでbaseだけが宣言する値はBASE-ONLY-UNVERIFIED（report生成時に解決したhash等も含む）、両方が欠落/nullならUNDECLARED。deviationsは配列、欠落時のみ空配列とし、型を含めて一致を要求する。CANONICALで非空deviationsを拒否する。modeに応じた完全な校正/認証適格性（canonical IDの実在、custom派生関係、manifest内容、認証identity等）はこの限定adapterでは判定せず、artifact_resolutionとcertification_identityをNOT-VERIFIEDとする。各項目の状態をJSON・text両方に出す。未宣言/片側だけの値を一致と表示しない。

既存X3 raw cell map（by_speech_channel_population_cell）はキー欠落または空dictのみ未記録として許容する。キーが存在する場合は値がdictでなければ拒否する。null、false、0、空文字列、空配列を空dict扱いしない。非空mapでは全Required channel、方向成分、sourceとの数値一致を検査する。

本試作の入力は3つのUTF-8 JSONファイル。base（3.8.0 report）、source（元の評価入力または未完了観測記録）、annex（下記の付加metadata）。欠測時のnull方向値を含むsourceは現行engineで採点可能な入力ではない。未完了の記録を新しい認証値として扱わない。重複key・非有限数、digest不一致、profile/calibration/date/coverage不一致、q不一致、余分なslot/方向や役割を拒否する。LEU name/versionはbaseで明示必須。sourceにもLEUがある場合はbaseと照合する。現行reportにLEUが入らない場合、推測で埋めず適切な記録済みLEUを持つ別の開発reportを用意する。本試作を使うため既発行証明書のreportを改変してはならない。

## 最小入力構造

```json
{
  "schema": "X-EVIDENCE-ANNEX/0.1.0",
  "base_report_sha256": "<exact base bytes SHA256>",
  "source_input_sha256": "<exact source bytes SHA256>",
  "evidence_status": "SYNTHETIC",
  "formal_protocol_sha256": "<SHA256>",
  "formal_gold_sha256": "<SHA256>",
  "formal_coverage_id": "SYNTHETIC-16",
  "slots": {
    "S-AA": {
      "acoustic_condition_id": "SYNTHETIC-clean",
      "directions": {
        "T->A": {
          "speaker": {
            "kind": "AI", "provider": "SYNTHETIC-provider",
            "model": "SYNTHETIC-tts", "version": "v1",
            "version_unknown_reason": null, "family": "SYNTHETIC-tts-family",
            "settings_sha256": "<SHA256>"
          },
          "listener": {
            "kind": "AI", "provider": "SYNTHETIC-provider",
            "model": "SYNTHETIC-asr", "version": "UNKNOWN",
            "version_unknown_reason": "provider withheld",
            "family": "SYNTHETIC-asr-family", "settings_sha256": "<SHA256>"
          },
          "planned": 16, "observed": 16, "missing": 0, "failures": 4,
          "benchmark_id": "SYNTHETIC-B",
          "gold_sha256": "<SHA256>",
          "records_sha256": "<SHA256>",
          "procedure_sha256": "<SHA256>",
          "uncertainty_method": "SYNTHETIC-DESCRIPTIVE"
        },
        "A->T": "<同じ構造の別方向record>"
      }
    }
  }
}
```

上記は説明用の未充足例であり、hash placeholderとA->T文字列のままでは拒否される。実行できる合成例は test_x_evidence_annex.py のfixture。人間roleのfieldはkind=HUMAN/population_protocol_id/settings_sha256のみ。AI identityを人間へ付さない。baseの評価日を各方向へ参照し、UNKNOWN version理由を表示。actual family independenceは検証せず、roleごとの宣言family数を表示する。3 family未満ならLIMITED-MODEL-COVERAGE。3以上でもcell別十分性・独立性・family macro-averageを保証しない。

初期adapterは現行engineのchannel keyに合わせ、Required channelにつき1 slotの限定形式とする。一般のpopulation/condition/model cellの集合、複数日、OptionalやN/A X3、形式未測定のreportは未対応。sourceのX3方向は全予定観測がある場合のみ[0,1]の数値を受理し、missingがあればnull必須、base X3 qもnullでなければ拒否する。欠測を0として採点しない。この制約は本adapterの範囲限定であり基底規格の欠測規約の改訂ではない。observed+missing=planned、failures<=observedを確認するが、fidelityと個別原本の整合性は未検証。role/benchmark/record hashesは宣言参照であり原本解決・個別採点を認証しない。

X1/X2はsourceの各2成分、X3は完全なsourceの各方向忠実度を用いて基底qの算術整合性を検査する（浮動小数許容1e-12）。X3はRequired cellの等重み幾何平均のみ。qの独立した新しい正本は作らない。JSON出力はbase/source/annexのhashと条件付き表示用に解決した値を保持。text表示は両証拠を分け、channel/direction/LEU/profile/calibration/date/役割/condition/欠測/family制限を明示する。P3/X3 overlapとX4 policyはbase参照値のみ、X3除外感度はNOT-ASSESSED-BY-ADAPTER。既存の重複防止規定を免除しない。

```sh
PYTHONPATH=reference python -B -m sfm_avle_ref.x_evidence_annex base.json source.json annex.json
PYTHONPATH=reference python -B -m sfm_avle_ref.x_evidence_annex base.json source.json annex.json --text
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_x_evidence_annex.py -v
```

## #131査読事項への条文補正（次期版への統合候補）

旧proposalを改変せず補正をここに記録する。次期規範統合時は下記を旧§4/§6に優先させる。

1. 比較スロットはchannel、direction、population protocol、acoustic condition、item対応、測定手順、sampling/weighting、資源、repairを固定した測定上の対応単位とする。実行時cell identityはさらに実際のrole/model/version/settings/provider/family、評価日時を含む。比較前にスロット集合と全snapshotの実行cell→スロット対応（全単位を欠落・重複なしに対応付ける）を登録する。構成置換がある比較では許容する置換、family構成と集約estimandを固定し、同じcell IDそのものを要求しない。全時点について同一比較種別・共通対応条件を検査し、隣接比較から全体の比較可能性を推移的に仮定しない。UNKNOWN versionはalias/provider/dateの記述を許すが、既知versionの差を同定した証拠ではなく、version driftの識別可能性はNOT-ASSESSEDとする。WITHIN-FAMILY-DRIFTとECOSYSTEM-COMPOSITION-CHANGEを別診断とする。現試作は単一snapshotのみを表示し、これらの比較の実装を含まない。
2. §11A.3.2の基底X3集約は方向の幾何平均と全Required cellの等重み幾何平均で固定する。方向内item weightingと別の診断estimandを基底cell重みと混同しない。例: cell q=.25,1 の基底q=.5。仮想重み.75,.25の幾何平均は約.353553であり別estimand、基底qの代替不可。固定した非負item重み w_i、W=sum w_i>0、S_obs=sum observed w_i f_i、W_missing=sum missing w_i の有限欠測平均boundsは [S_obs/W,(S_obs+W_missing)/W]。共通重み・同一項目の差の区間は、追加の共同制約がなければ周辺boundsの差と同じであり、自動狭小化を主張しない。方向平均の欠測boundsは非線形qの推論区間とは別である。現試作は区間推定せず欠測時にnullを保持する。
3. #131 §6のsource-bound表示を、今回の限定adapterとして実装する。今後、一般cell/複数snapshot、raw artifact解決と外部真正性、role別family macro-average、optional/N/A/未測定formal、完全なschema、実験記録の妥当性、P3共有率・相関・X3除外感度への対応を追加する。基底score/認証条件を変更するものではない。

## 検証と残課題

9回帰テストは合成入力のみ。初回の6件に加え、P2修正として校正identityの全13追加項目について正しい両原本digestを再計算した矛盾・source宣言に対するbase欠落/null・一致・片側宣言・型対照、mode/deviations、legacy mapの欠落/空dict/正しいmap/矛盾/不正型を検査する3件を追加した。実際のscore_evaluation/scored_to_report_input経路でraw成分が出力されないことを確認し、.25/1の2cell等重みq=.5、原本digest、矛盾、欠測・UNKNOWN、human/AI role、余分なslot、非有限値、重複key、契約変更を検査する。未実行の音声、人間/AIの習得、provider由来、実原本の真正性、独立性、統計的推論は検証しない。修正後のローカルPython未実行、最新CI/独立再査読待ち。#14は規範統合・一般schema/rendererの完成前であり全7チェックを維持する。#102は実schedule確認待ち、CI設定不変。実験承認0、#95阻害維持。
