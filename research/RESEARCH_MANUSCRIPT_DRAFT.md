# Research manuscript outline (work in progress; not a validation claim)

## Language-independent assessment and constrained Pareto exploration of artificial languages

### Abstract
SFM-AVLE separates language specification, interpretation fidelity, resource use, applicability, and evidence status. We investigate whether common semantic tasks and explicit resource constraints enable meaningful comparisons between language representations without optimizing the measurement standard for a preferred candidate. Current results comprise finite formal comparisons and synthetic/executable diagnostics. Independent empirical validation is not yet established. A preregistered local feasibility pilot terminated before inference; its missingness is preserved.

### Methods and evidence
Freeze the intended-use domain, language versions, semantic gold, control conditions, denominator, explanation resources, cost units, missingness, budgets, and development/confirmation split before responses. Use a common meaning/world panel; AST is a diagnostic comparator, not a causal decomposition. Report semantic correctness and costs jointly, retaining incomparable and missing conditions. A Pareto set is restricted to the registered sample and objectives. Do not use held-out results to select the language or change scoring.

### Results available for a future paper
- Formal matched comparison: [#108](https://github.com/xmeta/SFM-AVLE/pull/108), 8 representations, 16 structures and 128 structure/world cells per representation; exact finite checks. See [matched scope](lojban_tavi/MATCHED_SCOPE.md).
- Bounded code construction: [Tavi research](tavi/README.md), 6,560 meanings under fixed 16-symbol code and known boundaries; finite lower bound, not universal language optimality.
- Selective retry: [#142](https://github.com/xmeta/SFM-AVLE/pull/142), theoretical constrained retransmission trade-off, not actual network performance.
- Gold agreement: [#144](https://github.com/xmeta/SFM-AVLE/pull/144), 256 planned items independently checked; not 256 model responses.
- [Local pilot](lojban_tavi/LOCAL_WORLD_PILOT.md): 9 planned batches, 0 observed; startup stop, no empirical front.
- Construct evidence: [synthetic validation](../validation/README.md) and [executable MINIREL](../validation/executable/README.md), no CVL-3/4 award. See [#98](https://github.com/xmeta/SFM-AVLE/issues/98) for evidence ledger.

### Validity, limitations, and planned confirmation
Public finite examples do not demonstrate unseen semantic acquisition or natural human use. A single model and one batch per arm cannot estimate generalization uncertainty. Use-case transport requires the preregistered target population, sampling/coverage/weighting and post-run validity evidence contract in #143. Real users, human consent and ethics, audio and independent model/implementation confirmation remain pending. Preserve the #95 archive blocker and avoid treating reported aggregate counts as independently rescored evidence.

### Literature starting points (abstract/landing-page review only)
- Siska et al. (2024), benchmark distributional assumptions, DOI 10.18653/v1/2024.acl-long.560.
- Schmidgall et al. (2019), ETS RR-19-30, domain analysis and assessment design.
- ETS TOEFL iBT Technical Manual (2025), RR-25-12, validity and intended use.
Full-text critical review and final citations are outstanding; none of these references validates SFM-AVLE by itself.

### Publication gate
Before a scientific validation claim: secure original observations and independent rescoring, run viable preregistered development experiments, freeze candidate(s), conduct untouched independent confirmation with multiple models and applicable human/audio conditions, report uncertainty and evidence gaps. G01–G11 and R1–R6 remain managed in #98; no certification claim in this draft.


### 2026-12-04 JST: local real-model feasibility pilot 0.1.3
[実測報告](lojban_tavi/LOCAL_WORLD_PILOT_V013.md) と公開原本32件を追加。Qwen2.5-3B-Instruct Q4_K_M、9条件、各8世界セル、全9応答有効、各5/8、全45/72、欠測0、同一判断列。固定8/8制約frontは空、記述的frontはScope-2（表層32B、総834tokens）。共有課題・順序・説明コスト・キャッシュ等の交絡があり、表現効果の識別・独立一般化は未成立。旧停止0.1.1および実装例外0.1.2は保持。科学的な独立再現は未実施。否定的結果に基づき次の公開開発課題を検討するが、評価基準・候補を事後変更しない。


### 2026-12-04 JST: 0.2.0 semantic-decoding/world discrimination pilot
[実測報告](lojban_tavi/LOCAL_DISCRIMINATION_V020.md)。独立事前査読とCI後、同一Qwen2.5-3Bで18/18 HTTP200、欠測0、389.823秒。属性復号は全9batch形式不適合（18〜33文字、上限未到達、0/288は登録プロトコル上の失敗で意味理解0の証明ではない）。世界は適合5/9各8/16、全適合列FT交互、他4は17文字TF交互、40/144。両形式適合0、忠実度制約front・記述frontとも空、クロス集計null。言語差の識別・因果分離未達。公開59原本・ローカル補助108件区別、再計算成功。候補言語の変更は支持されず、出力インタフェース/単独対batchの公開開発対照を先に検証する。学習・人間・音声・外的妥当性・独立科学再現は未測定。旧0.1.xを変更しない。


### 2026-12-04 JST: 0.3.0 short-answer / order / grammar discrimination pilot
[実測報告](lojban_tavi/LOCAL_SHORT_ANSWER_V030.md)、[公開原本](lojban_tavi/local_short_answer_v030_evidence/)、[公開マッピングと再現](lojban_tavi/local_short_answer_v030_publication.json)。固定HEAD 72bf47f、独立承認6177399915、CI47189192975成功後、単一Qwen2.5-3B CPUで一回のみ実行。75/75 HTTP200、欠測0、352.272秒。主比較は復号形式3/18・属性6/72・構造0/18、世界形式31/36・18/36正答。31有効世界判断中30T/1F、完全列6候補中5候補TTTT、ロジバンTFTT（3/4）。全3 anchorの自由元順/入替/grammar世界batchがTFTF（9/9、各2/4）、元順→入替は各0/4意味セル一致。grammar単独復号3/3形式適合へ改善したが各ABAB・2/4、自由/grammar復号batchの出力一致・10/24。形式改善は意味理解の改善と別。反転両端2/36・関係2/36、非反転両端8/18・関係13/18（依存対）。全75要求30,173 tokens・wire105,632 bytes・response47,463 bytes。両front空、候補仕様を変更する実証根拠なし。公開230原本と非公開補助115件を区別、全原本/公開限定replay同値、リポジトリ相対CLI検証済み。0.1.3/0.2.0の契約・失敗は不変。単独/batch入力文脈、grammar実行順、単一モデル・公開2構造、独立holdoutなし。次は全候補の属性単独・対応grammar、文脈とラベル/位置を統制した対照、別モデルと候補凍結後の独立標本。人間・実音声・未知概念・外的妥当性・独立科学再現・CVL-3/4は未達。#95・正式256要求の代替でない。

追記（独立査読6177477680の指摘、固定gold再計算）：w07/w01/w08/w05の4世界は、外側否定なしのsee/xyでTFFT、see/yxでFFTT、help/xyでTFFF、help/yxでFFTFとなり、いずれも∀A∃Bと∃B∀Aの真理値ベクトルが同じ。従って世界判断の正答は量化順序の識別能力を立証しない。次期別契約にはw03等の作用域識別世界と別構造、軸ごとの最小対を固定する。既存原本・採点・契約は変更しない。


### 2026-12-04 JST: 0.4.0 balanced axis and response-channel discrimination
[実測報告](lojban_tavi/LOCAL_AXIS_V040.md)、[研究統合](lojban_tavi/LOCAL_AXIS_V040_SYNTHESIS.md)、[公開原本](lojban_tavi/local_axis_v040_evidence/)、[公開マッピング・再現](lojban_tavi/local_axis_v040_publication.json)。

# 0.4.0 停止結果の解釈（論文・Issue追記候補）

正式固定runは終了コード2、STOPPED（READINESS / DEADLINE）。経過124.55545166300726秒、予定144要求、試行0、観測0、評価POST 0。公開原本149件、補助原本212件を省略した公開候補が生成された。公開report JSONとpublication JSONの件数・停止記録を確認した。原因はreadiness期限超過という停止理由までしか確定しておらず、モデル、サーバ、資源その他の根本原因は未確定である。

0.4.0は全9候補に同一文脈・軸単独・Grammar・順序入替対照を適用する識別設計を改善したが、意味復号、真理値判断、形式適合、対照効果、応答時間・token費用は未測定。予定wire 390,694 bytesは計画上のサイズであり通信実績ではない。観測ゼロを正答ゼロ、能力低下、形式不適合、優位性の証拠として扱わない。主比較全観測・usageの条件を満たさず、frontはINCOMPLETE、両frontはnull（未算出）であり空集合ではない。#142有限理論と実モデル能力の証拠を分離する。

候補は維持し、今回の停止による選抜・棄却・言語仕様変更は行わない。G01〜G11の正式研究目標は未達のままとし、CVL-3/独立CVL-4、CLQI、認証効果を主張しない。固定runの再試行は禁止。停止原因の調査は評価POSTを伴わない別工程とし、将来の評価には別途事前登録・承認された契約が必要。公開原本からの再計算は科学的独立再現ではない。
