# 次期仕様提案：X Module の証拠区分とエコシステム条件付き表示

提案 ID: X-EVIDENCE-REPORT/0.1.0  
対象 Issue: #14（#77、#97、#98 R3/R5 に関連）  
状態: PROPOSED / 非発効 / 未実装の報告拡張  
基底仕様: SFM-AVLE 3.9.0-rc.3（基底評価 3.8.0）

## 1. 目的と変更の境界

X1/X2 の形式互換性と、X3 の実音響を経由する現在のエコシステムに依存した相互運用性は、異なる証拠を要求する。従来の X domain aggregate は維持するが、それだけから両構成概念を推定してはならない。S-TT や離散音素置換の形式成功、TTS 診断 IPA、実際の音響波形を同一の証拠として扱わない。

本稿は次期仕様へ移植する条文候補であり、既存の release candidate、3.8.0 正本、固定実験契約（#124を含む）を変更しない。X1–X4 の定義・式、Required metric/channel、profile floors、calibration/weights、Gate、CLQI-3、認証 schema/identity を変更しない。新しいスコア、証明書、CVL を作らない。既存レポートを本提案に適合したものとみなさず、後付けで不足 identity を捏造しない。

根拠と統合先（rc.3 の blob）:

| 既存箇所 | blob | 本提案の統合対象 |
|---|---|---|
| §11A X Module | fde35e4f7a516d923971710cda1239316c9a76d8 | §2–3、§5 |
| §5 channels | 85b3303f34f38faa9e56b5b89c970d729d9efa57 | §3 の役割区分を参照 |
| §11 speech | ed10fada1bcee6d7619a20b72f2665037e0a8545 | §5 の分業を維持 |
| §15 profiles | c15c45ec20d6a74386157d87290eafcc8998e6fe | Required と claim boundary を維持 |
| §21 AI study | 67bd08070373dbc9069dee899522fa973284cafa | §4 Temporal Stability |
| §22 uncertainty | 248db1c760936aa888924701fed1580643553057 | §4–5 を参照 |
| §22B comparison | 3816a7ccde15f3e66222decc2f10e644c1982e0e | 推論・比較規約を維持 |
| §24 minimum report | f67411dc15ed4b02b24b167977a3287ef849c6ec | §6 付属報告面 |
| §28 examples | 754a108a844930143598c4c9d7913a0eab661825 | §7 解釈例 |
| Appendix A | 32abc90def817cc55849521b043be4967d213038 | §8 checklist |
| Appendix B | d6720c9e4d99f450e6703f6c2bfc2e4ca1b08b80 | §6 表示形式 |
| §27L change summary | d433af578eb2d980056e87b7b32cbfb5c65db6a4 | 本節の変更境界 |

#124 の CROSS-MODAL-EVIDENCE/0.1.0 は合成例に対する限定診断であって、本提案の一般的な report schema を実装したものではない。親実装や契約の再利用を必須化しない。

## 2. §11A 追記候補：証拠の区分

次の二種類を区別し、評価結果・図表・比較・公開表示において区分を保持しなければならない（MUST）。

* **Intrinsic formal interoperability**: 宣言した LEU、canonical T/Φ、neutral structure、意味写像、formal parser/generator/conversion operator、benchmark/coverage subspace、gold CMR のもとで得られた X1/X2 の形式的証拠。実装・版・対象範囲に条件付けられるため、有限試験を全言語の数学的証明と表示しない。実音響・話者・聴者・TTS/ASR の性能を主張しない。
* **Ecosystem-dependent empirical interoperability**: 宣言した LEU と変換手順、実音響 A、評価期間、speaker/listener の population/model、channel、acoustic condition、資源のもとで得られた X3 の経験的証拠。X3 の値を言語仕様に固定された不変量として引用してはならない（MUST NOT）。

X1/X2 の成功は X3 の成功を含意しない。X3 の成功は X1/X2 の欠損、形式的曖昧性、G7 の不足を免除しない。文字一致、認識器による phone/token recovery、形式訂正率は必要に応じた補助診断であり、§4.4 の意味忠実度を置換してはならない。

CR-S・IL-A 等で X3 が Required のとき、Required cell と双方向要件を維持する。欠測を N/A または 0 に置換して Required の欠損を隠さない。Optional/非適用の場合も事前宣言された profile と coverage subspace の規則に従う。

## 3. §11A.3 追記候補：経験的 cell の同定

各方向の評価単位、cell、意味忠実度と対応する観測・失敗・欠測の分母を追跡できるようにする（MUST）。単一 cell 集約値を複数 model/family/condition の独立測定と数えない。

各 X3 cell に次を記録する（MUST）。

* LEU、benchmark ID/version、gold digest、fidelity/scoring policy、事前登録された sampling/weighting/failed-trial policy、刺激・音声源の生成条件。
* channel（S-HH/S-HA/S-AH/S-AA）、direction（T->A / A->T）、speaker population、listener population、音響条件。S-TT は X3 の実測 cell にしない。
* 実際に利用した役割別の主体。human role は population protocol ID、収録/提示・訓練条件・課題を記録し個人識別情報は公開しない。AI role は provider、exact model ID、version/snapshot、family、設定 ID/digest、voice または decoding/transcription 設定（該当時）を記録する。local/self-hosted の provider は配布元と実行主体を区別できる値を用いる。
* 評価日または開始/終了日、実行環境・変換/後処理/repair の構成、観測 ID と原本/採点記録の参照、§21 の family coverage と制約。
* 事前登録の planned denominator、observed、missing（理由別）、観測済み failure（理由別）、方向別の fidelity と不確実性、各 cell の q。missing は observed に含めず、観測済み failure の下位内訳を二重加算しない。

AI の正確な version が provider により非公開なら、公開 model alias・provider・評価日時・判明している設定を記録し、version は UNKNOWN、理由と比較/再現性の制約を表示する。架空の exact version を付与しない。これは既存の §21/§23 の要件の免除ではない。人間の役割に AI model/provider/version のダミー値を埋めない。

結果表示には少なくとも channel、評価日、役割別の model/provider/version/family（該当する AI 役割）、human population protocol ID（該当する人間役割）、condition、direction coverage、LEU、測定状態を含める。詳細な設定・原本・各 cell の全項目は同一表示から直接参照できる付属報告に置いてよい。値のみ切り出して「言語の音声互換性」と表示してはならない。

観測済み parser-invalid 等の failure と、取得・記録されず評価不能な missing を区別する。前者は既存 §11A.3.2 等の規則に従う。後者の扱いは事前登録された基底評価の規則に従い、本提案は score の新たな補完規則を導入しない。

## 4. §21 追記候補：Temporal Stability と比較可能性

Temporal Stability は X3 の ecosystem drift の補助診断であり、認証・CLQI に算入しない。X3 の単一 snapshot の値を安定性と呼ばない。異なる時点の値を比較する場合は、比較前に以下を固定する（MUST）。

* 比較対象の LEU、benchmark version/item 対応、gold content、semantic fidelity 定義、channel、方向、population protocol、acoustic condition、cell 集合と重み、集計/欠測規約、使用可能な資源・repair policy。
* 変更した ecosystem 要因（model/version/provider/family、voice、設定、変換 pipeline 等）、その他の変更の有無、評価時点、共有 item/speaker/listener/model-run の依存関係。
* 目標 estimand、反復、独立 sampling unit、区間推定法、比較方向、変更の許容範囲。

次の比較種別を明示する。

| 種別 | 適用条件 |
|---|---|
| WITHIN-FAMILY-DRIFT | 固定比較条件で role ごとの family/provider が同じ。異なる version/model/settings 等の変更を列挙 |
| ECOSYSTEM-COMPOSITION-CHANGE | 固定比較条件で family/provider 構成自体が変化。構成の変更と coverage を明示 |
| NOT-COMPARABLE | LEU、gold、item 対応、測定条件、Required cell 等の非許容変更、または比較に必要な identity 不足 |

複数要因の変更、同時点の system 選択や学習/参加者の変化がある場合、それを単一のモデル更新の因果効果と呼ばない。比較条件に適合しない snapshot は個別値としては報告できるが、drift の数値へ混ぜない。WITHIN-FAMILY と ECOSYSTEM-COMPOSITION の診断を暗黙にプールしない。

同じ条件で完全な X3 値 q_1,...,q_K が比較可能な K>=2 時点について、事前登録された時点等重みの記述的診断例は次式とする。

    mean = (sum q_t) / K
    variance = (sum (q_t - mean)^2) / K

これは観測された時点集合の母分散（population variance）であって、独立反復の標本分散、不確実性区間、時間的に定常な過程の保証ではない。単位は q の二乗。K=0/1 または比較不能/不完全なら、この診断値は null とし状態および理由を報告する。異なる時点間隔で等重みとする場合は時点平均であり時間積分ではない。各時点の方向・cell 別値、計画/観測分母と日時を保持し、差 q_after-q_before の符号規約を明示する。

欠測について、固定有限母集団の等重み item fidelity f_i∈[0,1] が欠測 m 件、予定 N>0 件、観測和 s の場合、追加仮定なしで方向別平均の可能範囲は [s/N,(s+m)/N]。事前登録の非等重みでは重み和で同様に計算する（重みの総和>0）。対照間の差は、同一項目・同一重みで個々の可能差を先に計算して集約する。これは有限欠測感度診断であり統計的信頼区間ではない。score算出/認証条件を置換しない。欠測で完全な X3 が得られない場合、完全観測の drift 点推定を表示しない。分母ゼロ、事前対象外、取得不能を区別し、0 を代入しない。

推論・区間推定・paired resampling は §22/§22B と整合する。共有依存関係を無視した独立 bootstrap、非線形集約への cluster score 平均の代用、探索的区間の符号だけによる改善確定は行わない。

## 5. 二重計上と profile の維持

* P3 の spoken semantic recovery と X3 の direction-specific transfer は別目的。trial 共有率、metric correlation、X3 除外感度分析に関する既存 §11A.3.4/§22 を維持する。相関が未定義なら null と理由（例: 定数、共同観測不足）を記録し、0 とみなさない。新しい表示面は加点軸でない。
* X4 の overhead vector と C3/H2/M1 の費用重複は §11A.4.3 の既存 overlap exclusion policy に従う。発話時間・復号時間・再送・手修正費を新表示の独立ボーナスとして算入しない。
* X1/X2/X3 の既存 q と domain aggregate は変えない。CR-S/IL-A 等の Required 条件、S-TT と empirical channel の区別、G7、formal/empirical claim restriction、3.8.0 の報告・認証正本を維持する。

## 6. §24 / Appendix B 追記候補：付属報告と表示

既存 modality_interoperability.X1/X2/X3/X4 と diagnostics の raw fields は正本のまま保持する。次期版の追加面は raw record/既存 field を参照する。q を複製・再計算して競合する正本を作らない。具体的な JSON pointer と cell ID は immutable report artifact に対して解決可能にする。下記は設計例であり schema 実装済みと主張しない。

```yaml
cross_modal_evidence:
  schema: X-EVIDENCE-REPORT/0.1.0
  base_report_sha256: null
  status: NOT-ASSESSED
  intrinsic_formal:
    status: NOT-ASSESSED
    leu_ref: /leu
    metric_refs: [/modality_interoperability/X1, /modality_interoperability/X2]
    formal_protocol_ref: null
    coverage_ref: null
    benchmark_gold_ref: null
  ecosystem:
    status: NOT-ASSESSED
    metric_ref: /modality_interoperability/X3
    planned_cell_ids: []
    cells: []
    # each cell: cell_id, channel, acoustic_condition_id,
    # direction_records (T->A / A->T, each role-specific identities,
    # evaluation period, benchmark/gold, procedure and raw record refs,
    # planned/observed/missing/failure counts, fidelity/uncertainty refs)
    model_family_coverage: null
    limitations: []
  temporal_stability:
    status: NOT-ASSESSED
    comparisons: []
    # each comparison: comparison type, scope and change manifest,
    # snapshot IDs, direction/cell refs, dates, K, estimator ID,
    # variance, signed difference, uncertainty method and limitations
  overlap:
    p3_x3_ref: /diagnostics/p3_x3_trial_share_and_correlation
    x3_exclusion_sensitivity_ref: null
    x4_policy_ref: /modality_interoperability/X4/overlap_exclusion_policy
```

新しい表示は適用時に intrinsic と ecosystem を別ブロックとする（MUST）。適用対象外と未測定を区別する。以下の表示は §7 の架空例 A の旧時点のみを抜粋したもの（実験値・認証値ではない）。

```text
SYNTHETIC EXAMPLE — NOT CERTIFIED / no actual measurement
LEU: SYNTHETIC-L1-v1; benchmark/gold: synthetic-16/v1
Intrinsic formal interoperability (declared 16 items):
  X1 1.00, X2 1.00
Ecosystem-dependent empirical interoperability (illustrative):
  X3 cell S-AA, T->A 0.25, A->T 0.25, q 0.25
  Date: 2000-01-01; condition: SYNTHETIC-clean
  Speaker: SYNTHETIC-provider / SYNTHETIC-tts / v1 / family-T
  Listener: SYNTHETIC-provider / SYNTHETIC-asr / v1 / family-L
  LIMITED-MODEL-COVERAGE; one cell; details in synthetic example
  Temporal Stability: see two-snapshot example (not scored)
P3/X3 overlap: NOT-MEASURED; X4: NOT-MEASURED
No general speech or certification claim
```

## 7. §28 追記候補：解釈例

架空の16件の固定母集団、各 X1/X2 成分・X3 方向の分母16、binary exact semantic fidelity に限定。以下は #124 の合成対照と同じ計算で、現実の Tavi や Lojban の実績ではない。

| 例 | X1成分 | X2方向 | X3旧方向 | X3新方向 | X1/X2 | X3旧→新 | 2時点分散 |
|---|---|---|---|---|---|---|---|
| A: 形式良好/音声支援不足 | 16/16,16/16 | 16/16,16/16 | 4/16,4/16 | 8/16,8/16 | 1,1 | 0.25→0.50 | 0.015625 |
| B: 形式不十分/音声支援良好 | 8/16,8/16 | 8/16,8/16 | 12/16,12/16 | 16/16,16/16 | 0.5,0.5 | 0.75→1.00 | 0.015625 |

A/B ともそれぞれの架空 LEU の仕様・課題を変えず speaker/listener の版だけを変えた仮想例とする。A は形式的互換性を音声実用性と同一視できないことを示す。B は経験的な補助変換・文脈・後処理などを含む別 pipeline の高成績から形式的可逆性を推論できないことを示す。同じ欠陥のある formal operator だけで全件を復元できるとは主張しない。旧→新の差は +0.25、母分散 (0.25)^2/4。いずれも評価条件付きの記述診断であり、統計的有意差・因果・認証は主張しない。

欠測対照: 16予定、8成功、4不正解、4欠測なら [0.50,0.75] が固定有限母集団の平均成功率の可能範囲で、観測済み12件だけの 8/12 を全予定分母の値とみなさない。これは基底の score 算出例ではない。

## 8. Appendix A 追記候補：適用時の確認

- [ ] X1/X2 の形式証拠と X3 の実音響証拠を別表示し、同一の言語固有値とみなしていない。
- [ ] X3 の role/direction 別の model/provider/version/family、評価日、population、channel、condition、設定・資源・原本の参照を明示した（利用不能 identity は理由と制約を表示）。
- [ ] Required cell、双方向、失敗/欠測、family coverage、基底 score/認証条件を維持した。
- [ ] Temporal Stability の scope、変更要因、snapshot、分母、比較種別、推定方法と比較不能状態を記録し、独立推論と記述診断を区別した。
- [ ] P3/C3/H2/M1 との既存重複防止・感度分析を維持した。
- [ ] 合成例を実測、formal proof、CVL 昇格または認証値として引用していない。

## 9. #14 の受入対応と残作業

| 受入基準 | 提案内の対応 | 残作業 |
|---|---|---|
| intrinsic / ecosystem 定義 | §2 | 次期版の規範統合・査読 |
| model/provider/date/channel 表示 | §3、§6 | 実 report/display 検証 |
| X3 の不変量扱い禁止 | §2–4 | 次期版の表示確認 |
| 別 report fields | §6 | versioned schema、実装、適合例 |
| Temporal Stability | §4 | 規範統合・比較対照 |
| 双方向の解釈例 | §7 | §28 統合 |
| double counting | §5、§8 | 既存規約不変の確認 |

全7基準の具体案を提出するが、規範統合・実装・独立査読前に受入チェックを付けない。現行 #14 / #77 第5 / #97 / #98 の未完了条件は維持する。人間・AI・実音声の実測、別 family、費用、独立 holdout は本稿の範囲外。次期版の統合は release candidate の固定参照と旧証拠の再現性を維持できる別版・別 PR として行う。#102 の CI 設定は変更しない。
