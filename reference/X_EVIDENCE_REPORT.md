# X-EVIDENCE-REPORT/0.1.0 — rc.4 付属報告の参照形式

Refs #14 #77 #97 #98。先行契約 7ee297e、blob 9679e1bc18d34093827c6e829b850ec88c010090。#134 HEAD 7d5bf78、正式APPROVED、CI 47123828261 全10job成功、両Python各310テスト、全体AsciiDocレンダリング成功、merge 4e6cb7a。§11B/§24.1の報告面の限定参照実装。旧版の採点器・report/certificate・rc.4条文・固定実験は変更しない。

## 対象と利用

従来 #132/133 は1 Required cell/channelに限定されていた。本形式は同じchannel内の複数のpopulation cell、Required/Optional/N/A、欠測・未評価を分離する。1 cellの各roleは一つの固定宣言system（human populationまたはAI model/version/family/provider）に限定し、方向別設定は別記録とする。複数system/familyを一つのcell内でmacro集約する一般形式は未対応。これはrc.4の唯一の適合形式ではない。

入力は三つのUTF-8 JSON原本。baseは3.8.0 report、sourceはrc.4観測記録（通常のengine採点入力そのものではない）、bindingは厳密に以下のfieldを持つ。

```json
{"schema":"X-EVIDENCE-REPORT/0.1.0","base_report_sha256":"<SHA256>","source_input_sha256":"<SHA256>"}
```

sourceの構造（値やIDの例は test_x_evidence_report.py のfixture参照）:

* profile: 基底reportに対応するprofile_id、calibration_id/equivalence_id/modeと明示済み校正identity、required_metrics、required_text_channels、required_speech_channels、required_cross_modal_directions、required_empirical_cross_modal_channels。親#132の校正照合規則を再利用。required_metricsと以下のapplicabilityを一致させる。canonical registryやprofileの真正性・全Requiredの完全性そのものは判定しない。
* leu, evaluation_date: 基底reportと一致する明示的なLEU全object（language_name/version必須）、ISO日付。
* applicability: X1/X2/X3それぞれREQUIRED/OPTIONAL/N/A。
* formal: X1/X2各々status、evidence_kind（FORMAL/SYNTHETIC）、components（X1 neutral_structure_agreement/semantic_correctness、X2 text_roundtrip/phonology_roundtrip）、refs（protocol/benchmark_gold/coverageのSHA256、N/Aはnull）。成分未測定はnull、両成分なしNOT-ASSESSED、一方のみINCOMPLETE、両成分ありCOMPLETE。N/Aは両成分nullかつrefs null。基底qは両成分がある場合の幾何平均と照合。Optional formalの両成分が揃っていても基底qがnullなら観測状態COMPLETEと成分を保持し、base_qをnullのまま報告する。基底の採点器はRequired metricのみ採点するためである。Optionalの基底qが存在する場合は成分からの値と厳格に照合し、追加加点しない。Required COMPLETEでは基底qのnullを拒否し、INCOMPLETE/NOT-ASSESSED/N/Aでは非nullの基底qを拒否する。既存raw成分との照合はOptionalでも省略しない。
* planned_cells: distinct cell IDをkeyとするobject。各valueはapplicability(REQUIRED/OPTIONAL)、channel、condition_id、speaker_population_id/listener_population_id、planned（T->A/A->Tの正整数分母）、role_identities（speaker/listenerそれぞれの実行identityからsettings_sha256を除いたもの）。評価前に固定すべき宣言を記録する。事前登録の真正性は判定しない。
* cells: planned_cellsと同一ID集合。各valueはT->A/A->T record object。各方向にspeaker/listener（#132のrole形式）、date、evidence_kind（EMPIRICAL/SYNTHETIC）、observed/missing/failures、missing_reasons/failure_reasons（正整数countを理由別に集計、合計一致）、fidelity（欠測時null）、refs（benchmark/gold/procedure/sampling/resources/repair/records/uncertaintyのSHA256）。各digestはその内容を保持する外部artifactへの宣言参照。procedureには変換条件・刺激/音声源・voice/decoding等、samplingには重みや失敗規約を含む。実体の参照解決は未実装。明示的に未開始の方向もobserved=0, missing=planned, fidelity=nullで残す。

```sh
PYTHONPATH=reference python -B -m sfm_avle_ref.x_evidence_report base.json source.json binding.json
PYTHONPATH=reference python -B -m sfm_avle_ref.x_evidence_report base.json source.json binding.json --text
PYTHONPATH=reference:. python -B -m unittest discover -s reference/tests -p test_x_evidence_report.py -v
```

## 集約と状態

各方向の観測分母はobserved+missing=planned、failures<=observed。観測数と忠実度の個別trial原本への一致は未検証。方向固有settings以外のrole identityは両方向およびplanと一致。human population protocolはplanと一致。AI version UNKNOWNの理由を必須とし表示する。S-TTは拒否。cell内の証拠種別混在、Required集約の合成/経験的種別混在を拒否。各cellのqは双方向完全なら幾何平均、欠測ならnull。Required X3のqはRequired cellのみの等重み幾何平均（zeroは0、欠測はnull）。Optional cellはRequired集約から除外し、OptionalのみのX3はbase aggregate nullの限定形式。Required channelの集合一致、Required X3の非空、N/A X3の空を検査。各cellとaggregateでCOMPLETE/INCOMPLETE/NOT-ASSESSED/N/Aを区別する。COMPLETEは予定観測の完全性であり実測真正性・認証合格ではない。base raw fieldsがある場合は限定shapeで照合し、未対応legacy directional aggregateは拒否する。

JSON出力はintrinsic_formalとecosystemに分離し、planned_cells、cells、方向別証拠、role別family宣言数を保持。textは両区分、profile/calibration/LEU、cell ID、条件、方向、日時、役割、model/provider/version/family、欠測、証拠種別を表示する。C0/C1制御文字、format/surrogate/line/paragraph separatorを表示入力から拒否する限定規則。自然言語表記に必要なformat文字を許容する別方式は設計可能であり、評価対象言語そのものを制限する規範ではない。全family宣言が3以上でも独立性を認証しない。raw値はJSON/textの表示用に転記し、既存report qとの矛盾を拒否する。

Temporal StabilityとP3/X3 overlap、X4 policyは既存base diagnosticsを参照するだけで、新たな一般比較・感度推定は行わない。現行の§11B.3、#133限定診断は別に維持する。原本digestは同一bytesへの拘束であって原本の真正性を証明しない。基底reportの適合性、校正manifestの実体、参照解決、事前登録、試行別fidelity、独立性、実音響、統計的推論は未検証。base/sourceを変更せず、追加のscore/認証を発行しない。

## 検証

8件の合成回帰（同一channel複数RequiredとOptional欠測、Required欠測/zero/未評価、Optional/N/A、role対応/UNKNOWN/S-TT、破損入力/参照/型/証拠種別/制御文字、exact bytes/契約変更）。generate_minimum_reportを使った合成開発report経路。例: Required cell q=.25,1なら等重み幾何平均=.5。Optional q=.81を追加しても.5、Optional欠測時も.5。初回査読（HEAD 9de6702、CI 47136995553全10job成功、両Python各316テスト）でOptional formalのCOMPLETE/base nullを拒否するP2が指摘された。修正後はX1/X2それぞれについて実際のscore_evaluation→scored_to_report_input→generate_minimum_reportでOptionalを基底採点から外した対照、Optional基底値の一致・矛盾・raw成分矛盾、Required/Optional/N/Aと成分0/1/2件・基底null/正値/矛盾の組合せを追加する。合成fixtureの3cellは条件IDと方向別records digestを別にした。これは実際の原本や事前登録の一意性を証明しない。親moduleの実行pathも検査する。model_family_coverageは宣言されたfamily集合であり実測coverageではない（未観測・合成も含む）。観測coverageの分離、重複cellの一般的な意味同一性検査、参照解決・一般schemaは別途必要。

#134査読の非阻害事項: 形式証拠単独で実音響成功を主張してはならないことと、事前登録された予測妥当性の研究を排除しないことを区別する。§11Bの例A/Bは各例内でLEUを固定する別々の架空対照。比較推論には§22/22Bの独立sampling unit・共有依存・推論法を事前登録する。規範本文の修正は版管理された別提案で扱う。

実験/API/費用なし。修正後のローカルPython未実行、CI・独立再査読待ち。#14は規格受入と実装受入を区別。#102実schedule待ち、#77第5/#97/#98実証、#95阻害を維持。
