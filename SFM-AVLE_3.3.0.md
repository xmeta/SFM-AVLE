# SFM-AVLE 3.3.0
## Scientific Framework for Measuring Artificial, Verification, and Co-reasoning Languages
### 科学的人工・検証・共推論言語評価標準 — 完全仕様書（改訂版）

**Status:** Research Candidate Standard
**Version:** 3.3.0
**Supersedes:** 3.2.1
**Date:** 2026-08-24
**Primary language:** Japanese
**Primary outputs:** 多次元品質プロファイル、Pareto比較、条件付きCLQI-3、認証状態
**Normative keywords:** MUST / SHALL = 必須、SHOULD = 推奨、MAY = 任意

> **3.3.0の位置づけ:** 本版は3.2.1を基底とし、テキストsurfaceと音声surfaceを別々に評価するだけでなく、**同じ意味を保ったまま相互変換できるか**を独立に測定する Modality Interoperability Module（X1–X4）を導入する機能改訂である。3.3.0は、文字列・空白・句読点・表記揺れの完全一致を相互変換成功条件とはしない。成功条件は、modality-neutral structureおよびCMRを介した意味同値である。formalなText↔Phonological Surface、実音声を介するempirical transfer、変換時のoverheadを分離し、TTS/ASRや人間の能力で言語仕様自体のcross-modal曖昧性を隠すことを禁止する。変更点の全体像は §27E に一覧する。

---

# 0. 要旨

SFM-AVLE 3.3.0 は、人工言語、論理言語、制御自然言語、形式化対話言語、および人間–AI共推論言語を、再現可能な形式試験・人間実験・AI実験・統計的手続きによって評価するための標準である。

評価は次の4層に分離される。

1. **Measurement Layer** — 実際に観測・証明する量
2. **Calibration Layer** — 生測定量を用途別の0–1品質値へ写像する手続き
3. **Aggregation Layer** — 領域スコア・Pareto比較・CLQI-3
4. **Certification Layer** — Hard Gate、Profile Floor、再現可能性要件

3.1.0までに、未知構成概念のゼロショット表現（C2/C3/C3a）、対話的修復コスト（C5）、データ/命令境界（V3）が中核測定へ導入された。

3.2.0では、Speech Module（P1–P3）がevaluation channelでparameterizeされていなかった欠落を修正し、`S-HH`, `S-HA`, `S-AH`, `S-AA`, `S-TT` を導入した。

3.2.1は、その音声channel設計を維持したうえで、標準全体をtotal specificationとして閉じた。

**3.3.0はさらに、テキストと音声を「同じ言語の異なるsurface」として相互運用できることを正式な評価対象へ昇格する。**

特に次を保証する。

> **(1) 音声評価では「誰が発し、誰が受け取るか」に加え、人間のL1群・AI model family等のspeaker/listener populationを区別する。**
>
> **(2) P1は形式的一意分節性と経験的boundary/lexical recoveryを分離し、P3のscoreはsemantic intelligibilityを主対象としてword recoveryの二重計上を避ける。**
>
> **(3) C5、NGR、V1その他のratio/F-scoreについて、空集合・分母0・到達不能を明示的状態として処理する。**
>
> **(4) Text SurfaceとPhonological/Spoken Surfaceの相互変換は、literal string equalityではなくmodality-neutral structureとCMRの同値によって判定する。**
>
> **(5) formal conversion（X1/X2）と、人間・TTS・ASRを介するempirical conversion（X3）を混同しない。**
>
> **(6) 変換overhead（X4）は原則diagnosticとして保持し、C3/H2/M1とのdouble countingを禁止する。**
>
> **(7) 3.3.0は旧版を別途参照しなくても実装できる完全仕様書である。**

# 1. 評価哲学

## 1.1 言語設計様式ではなく観測可能な能力を評価する

SFM-AVLEは以下を直接加点しない。

- CV音節である
- 語根数が少ない
- 造語規則がある
- 接辞が規則的である
- PEG / LL / LRで書かれている
- 型システムが存在する
- 一語で表現できる

これらは**設計上の手段**であって、品質そのものではない。

評価するのは結果である。

例:

- 未知概念を正確に伝えられるか
- 短く伝えられるか
- 学習者が規則を実際に習得できるか
- 別実装が同じ意味を得るか
- verifierが実際に誤りを検出できるか
- **聞き返しが許されたとき、実際に伝達コストが下がるか**
- **データとして書かれた内容が、命令として誤読されないか**
- **音声チャネルの組み合わせ（誰が発声し誰が聞くか）を明示した上で、実際に意味が伝わるか**
- **テキストと音声の間を変換したとき、表層文字列ではなく意味・構造が保持されるか**

## 1.2 忠実度を効率より優先する

「短いが誤解される言語」が効率指標で高得点になることを禁止する。

効率は必ず、意味忠実度制約

\[
F \ge \tau
\]

を満たす条件下で測定する。

すなわち、

\[
\text{Efficiency} = \text{best cost subject to semantic fidelity constraint}
\]

であり、単純な

\[
\frac{\text{accuracy}}{\text{length}}
\]

ではない。

## 1.3 単一総合点を一次成果物にしない

一次成果物は、

- raw metrics
- uncertainty
- domain profile
- Pareto position
- gate/floor status

である。

CLQI-3は二次的な用途別指数である。

## 1.4 形式的性質・人間性能・AI性能を混同しない

- Grammar determinacyは形式的・実装的に試験できる。
- Human learnabilityは被験者実験が必要である。
- AI interoperabilityはモデルと時点に依存する。
- Formal soundnessはproof artifactで評価する。

一方を他方の代理として扱ってはならない。

この原則は音声モダリティにも同等に適用する。音韻列上の一意分節可能性という形式的性質（§11.1 P1-formal）と、実際の人間またはAI listenerによるboundary/lexical recoverability（§11.1 P1-empirical）は異なる証拠であり、一方を他方の代理として報告してはならない。

同様に、Text↔Phonological Surfaceの形式的可逆性（§11A X1/X2）と、実音声・TTS・ASR・人間を介した経験的相互変換（§11A X3）も異なる証拠である。ASRが高性能だからformal mappingの曖昧さを無視すること、またformal mappingが完全だから実音声でも相互変換できると推定することを禁止する。

## 1.5 未測定値の補完を禁止する

Required metricが未測定なら、そのprofileのCLQI-3は原則 `NA` とする。

「似た言語だから0.9程度」などの推定補完は禁止する。

## 1.6 集約関数の選択は事前に理論的根拠を明記する

二値・多値を統合する際、集約関数は結果確認前に選択し、その理由を記録する。

- **調和平均（F型）:** precision/recallのように同一復元結果の相補的側面を統合し、どちらかの低値を強く罰する場合。
- **幾何平均:** 異なる必要条件を乗法的に統合する場合。一成分が0なら統合値も0とし、両条件の成立を要求する。0より大きい範囲では算術平均より低値側に敏感だが、調和平均ほど低値側へ強く引かれない。
- **算術平均 / macro-average:** population・category・conditionを、各セルを独立な比較対象として等重みに扱う場合。ただしcell weightingは事前登録する。

P1のformal/empirical統合では、形式的保証と経験的到達を異なる必要条件として扱うため幾何平均を用いる。どちらかが0なら統合値も0となることを意図した設計であり、「片方の価値が残る」ことを意味しない。component値は必ず別々に報告する。

各metric定義部に採用関数と一文根拠を付す。この根拠なしに集約関数を変更してはならない。

# 2. SFM-AVLE 3.3.0のアーキテクチャ

3.3.0も固定個数の指標を作ること自体を目的にしない。

評価項目は、**Core Measures** と **Conditional Modules** に分かれる。

## 2.1 Core Measures

| ID | 名称 | 主対象 |
|---|---|---|
| F1 | Structural Determinacy | 構文決定性 |
| F2 | Canonical Round-trip Integrity | AST往復忠実度 |
| F3 | Semantic Canonical Fidelity | 意味表現忠実度 |
| F4 | Independent Implementation Agreement | 独立実装一致 |
| C1 | Known-world Semantic Fidelity | 既知概念通信 |
| C2 | Open-world Compositional Generalization | 未知構成概念通信 |
| C3 | Constrained Semantic Efficiency Frontier | 忠実度制約下の通信効率 |
| C4 | Perturbation Robustness | ノイズ・変形頑健性 |
| **C5** | **Interactive Repair Efficiency** | **対話的修復による効率向上（3.1.0新規）** |

## 2.2 Conditional Modules

### Verification Module

- V1 Static Constraint Detection Quality
- V2 Formal Assurance & Critical Failure Rate
- **V3 Instruction–Data Boundary Integrity（3.1.0新規）**

### Human Module

- H1 Acquisition Efficiency
- H2 Online Processing Efficiency
- H3 Human Auditability

### Speech Module（3.2系でchannel parameterization）

- P1 Lexical/Boundary Recoverability — **formal component と empirical component（channel別）に分離**
- P2 Articulatory Accessibility — **human speaker側の調音容易性に限定**
- P3 Spoken Intelligibility — **speaker population × listener population × acoustic conditionで測定**

### Modality Interoperability Module（3.3.0新規）

- X1 Formal Cross-Modal Equivalence — **canonical Text / Phonological Surfaceが共通のmodality-neutral structureとCMRへ収束するか**
- X2 Cross-Modal Semantic Round-trip Integrity — **Text→Phonology→Text / Phonology→Text→Phonologyで意味が保持されるか**
- X3 Empirical Cross-Modal Transfer Fidelity — **実音声・人間・TTS・ASRを含む相互変換で意味が保持されるか**
- X4 Cross-Modal Conversion Overhead — **変換固有の追加cost。原則diagnostic、条件付きでscored**

### Machine Module

- M1 Computational Resource Efficiency

### Discourse Module（3.1.0新規・Optional）

- D1 Cross-utterance Reference & State Tracking

### Equity Overlay

- E1 Cross-population Equity

---

# 3. Language Evaluation Unit — LEU

評価対象は単なる言語名ではない。

\[
LEU = (L,G,\Lambda,\Sigma,P,U,C^A,C^S,V,X,B)
\]

ここで、

- \(L\): 言語仕様version
- \(G\): grammar
- \(\Lambda\): lexicon / morphology
- \(\Sigma\): semantic specification
- \(P=\{P_m\}\): modality-indexed parser family（例: text, canonical phonological surface）
- \(U=\{U_m\}\): modality-indexed canonical generator / unparser family
- \(C^A\): AST canonicalizer
- \(C^S\): semantic canonicalizer
- \(V\): verifier / constraint checker
- \(X\): modality interoperability specification（supported modality set、modality-neutral projection、cross-modal conversion rules）
- \(B\): benchmark configuration

である。

評価報告は少なくとも以下を固定する。

```yaml
language_version: ""
grammar_version: ""
lexicon_version: ""
semantic_spec_version: ""
parser_version: ""
parser_commit: ""
text_parser_version: ""
text_generator_version: ""
phonological_parser_version: ""
phonological_generator_version: ""
modality_interoperability_spec_version: ""
canonicalizer_ast_version: ""
canonicalizer_semantic_version: ""
verifier_version: ""
benchmark_versions: []
profile: ""
evaluation_date: ""
```

---

# 4. Canonical Meaning Representation — CMR

## 4.1 目的

異なる言語を「同じ意味課題」で比較するには、言語外部の意味基準が必要である。

SFM-AVLEでは、benchmarkごとに **Canonical Meaning Representation (CMR)** を定義する。

CMRは特定人工言語の文法構造を模倣してはならない。

## 4.2 最低表現要素

適用可能なbenchmarkでは、CMRは少なくとも以下を区別できることが望ましい。

- entity / variable
- predicate / relation
- semantic role
- quantification
- negation
- scope
- time
- modality
- reference binding
- comparison
- number / unit
- uncertainty
- logical connection

## 4.3 CMR同値

意味表現 \(m_1,m_2\) の同値は、version固定されたcanonicalizer \(C^S\) により、

\[
m_1 \equiv m_2
\iff
C^S(m_1)=C^S(m_2)
\]

とする。

完全normal formが決定不能・非実用的な場合は、proof checkerを用い、

- `EQUIVALENT`
- `NOT_EQUIVALENT`
- `UNDECIDED`

を区別する。

`UNDECIDED` を成功として数えてはならない。

## 4.4 Graded Semantic Fidelity（3.1.0: 未定義ケースを明記）

完全一致だけでは部分的誤解の大きさを扱えない場合、CMRを事前規定されたsemantic propositionsに分解する。

gold proposition集合を \(A\)、復元集合を \(\hat A\) とし、重み \(w(a)\) を用いて、

\[
P_s =
\frac{\sum_{a\in A\cap \hat A}w(a)}
{\sum_{a\in \hat A}w(a)}
\]

\[
R_s =
\frac{\sum_{a\in A\cap \hat A}w(a)}
{\sum_{a\in A}w(a)}
\]

\[
F_s = \frac{2P_sR_s}{P_s+R_s}
\]

とする。ここでP/Rは「同じ復元結果の二側面」であり、片方の高さでもう片方の低さを相殺すべきでないため、§1.6の基準により**調和平均**を採用する。

**未定義ケースの規約（3.1.0追加、必須）:**

| ケース | 規約 |
|---|---|
| \(\hat A=\emptyset\)（何も復元されなかった） | \(P_s\) は未定義。この場合 \(F_s := 0\) とする。 |
| \(A\cap\hat A=\emptyset\) かつ \(\hat A\neq\emptyset\)（復元されたが全て誤り） | \(P_s=R_s=0\) となり \(F_s\) は0/0で未定義。この場合も \(F_s := 0\) とする。 |
| \(\sum_{a\in A}w(a)=0\)（gold命題集合が空、通常は仕様エラー） | 当該itemをbenchmarkから除外し、除外率を報告する。 |

この規約はbenchmark実装が独自に補完してはならず、report時に上記の場合分けが発生した件数を必須報告する。

否定反転、量化スコープ反転、参照対象の取り違え等を **critical feature** として指定できる。

critical featureを誤ったitemは、benchmark仕様により最大fidelityを制限してよい。

## 4.5 Semantic Coverage Matrix（3.1.0新規・診断値）

C1/C2の集約fidelityは、§4.2に列挙されたCMR primitive typeごとの性能差を平均の中に隠してしまう。3.1.0では、次を**診断値**として必須報告する（集約スコアには算入しない）。

CMR primitive type（entity, predicate, quantification, negation, scope, time, modality, reference binding, comparison, number/unit, uncertainty, logical connection）× novelty class（O1–O4, §6.3）のクロス集計として、各セルのgraded fidelity（§4.4）をヒートマップまたは表で報告する。

目的は、失敗が全体に薄く分散しているのか、特定の意味範疇（例: scopeとmodalityの相互作用）に集中しているのかを区別することである。このMatrixはCLQI-3や domain scoreへは反映されず、§22 Sensitivity Analysisと並置される診断情報として扱う。

---

# 5. 評価チャネル

同じ言語でも、誰がencodeし、誰がdecodeするかで性能は異なる。

標準テキストチャネルは次である。

| Code | Encoder | Decoder |
|---|---|---|
| HH | Human | Human |
| HA | Human | AI |
| AH | AI | Human |
| AA | AI | AI |
| TT | Deterministic Tool | Deterministic Tool |

各profileはRequired channelを指定する。

AIチャネルではexact model identifier、prompt、decoding parameter、評価日を固定する。

人間チャネルではL1、事前経験、訓練量を記録する。

C5（Interactive Repair Efficiency）を測定するチャネルでは、上記に加えturn数上限、1ターンあたりの通信コスト計測方式、修復要求の発話形式（自由発話か定型か）を事前固定する（§8.5）。

## 5.1 音声モダリティにおけるチャネル

音声ではencoder/decoderだけでなく、媒体変換の段階（production / perception）が実験条件を大きく変える。したがって音声チャネルは`S-` prefixを必須とする。

### 5.1.1 音声チャネルの定義

| Code | Speaker（発声） | Listener（聴取） |
|---|---|---|
| S-HH | Human（肉声） | Human（人間の聴取） |
| S-HA | Human（肉声） | AI（ASRまたは直接音声入力モデル） |
| S-AH | AI（音声合成 / TTS） | Human（人間の聴取） |
| S-AA | AI（音声合成 / TTS） | AI（ASRまたは直接音声入力モデル） |
| S-TT | Deterministic phoneme tool | Deterministic phoneme recognizer / segmenter |

### 5.1.2 S-TTの位置づけ

S-TTは規範的な決定的パイプラインであり、実際の音響現象を経由しない。P1-formalの検証に用いる。S-TTでの高得点はP2/P3の高得点を意味しない。

### 5.1.3 Speaker / Listener population

音声チャネルだけではpopulation差を表せない。各実験cellは少なくとも次を持つ。

- Human speaker: L1群、地域/方言等の事前登録されたspeaker population
- Human listener: L1群、地域/方言等の事前登録されたlistener population
- AI speaker: TTS model family、version、voice/speaker setting
- AI listener: ASR / audio model family、version
- acoustic condition: clean/noise/speaker variation等

S-HHではspeaker populationとlistener populationを別軸として保持し、単一の`L1 group`へ潰してはならない。

### 5.1.4 AIチャネルの追加要件

S-HA、S-AAでAI listenerを含む場合、§21のAI-study Requirementsとmodel-family要件を適用する。

S-AH、S-AAでAI speakerを含む場合、TTSのexact model/version、voice/speaker設定、sampling parameterを固定する。複数voiceを用いる場合、model-family内の集約規則を事前登録する。

### 5.1.5 Profileでの宣言義務

Speech moduleを含むprofileは、評価前にRequired speech channel集合

\[
\mathcal C_S \subseteq \{\mathrm{S\!\!\!-HH},\mathrm{S\!\!\!-HA},\mathrm{S\!\!\!-AH},\mathrm{S\!\!\!-AA},\mathrm{S\!\!\!-TT}\}
\]

を宣言しなければならない。

Speech Accessibilityを認証対象に含めるprofileは、**S-TTと少なくとも1つのempirical speech channel（S-HH/S-HA/S-AH/S-AA）をRequiredに含めなければならない。** これによりP1-empiricalの空集合を禁止する。

異なるchannelの結果を宣言・区別なしに平均・合算してはならない。


## 5.2 Cross-modal conversion path（3.3.0新規）

3.3.0では、音声とテキストを単に別channelとして測るだけでなく、同一の意味を保持してsurface間を移行できるかを測る。

formal cross-modal試験では、次のsurfaceを区別する。

- **T**: canonical Text Surface
- **Φ**: canonical Phonological Surface（規範的音素/音韻token列。実音響ではない）
- **A**: Acoustic Surface（実音声、録音、TTS出力等）

formal direction集合は、

\[
\mathcal D_X=\{T\rightarrow\Phi,\ \Phi\rightarrow T\}
\]

とする。「Text–Speech interoperable」「音声と文字が相互変換可能」等を主張するprofileでは、**両方向をRequired**としなければならない。

### 5.2.1 Modality-neutral projection

各surface parserの出力を共通構造へ写すprojectionを \(J_m\) とする。

\[
N_m(x)=J_m(P_m(x))
\]

ここで \(N_m(x)\) はmodality-neutral structureである。言語がtext/spokenで異なるsurface ASTを持つこと自体は許されるが、cross-modal claimを行う場合、semantic distinctionを失わず比較可能な共通projectionを仕様として提供しなければならない。

canonical generatorを \(G_T,G_\Phi\) とし、

\[
K_{T\rightarrow\Phi}=G_\Phi\circ N_T
\]

\[
K_{\Phi\rightarrow T}=G_T\circ N_\Phi
\]

をformal conversion operatorとする。

### 5.2.2 Literal surface identityを要求しない

cross-modal successの標準判定として、次を要求してはならない。

\[
text_{before}=text_{after}
\]

または、句読点・空白・大小文字・Unicode normalization・prosody marker等のsurface完全一致を成功条件としてはならない。

要求するのは、§11Aで規定するmodality-neutral structureまたはCMRの同値である。canonical textへ戻した際に表記が変わっても、意味・scope・reference・quotation等のsemantic distinctionが保存されていれば成功し得る。

ただし、profileが**canonical surface preservation**を別途主張する場合は、literal/canonical equalityを追加diagnosticまたはHard Gateとして宣言してよい。その主張を一般のcross-modal interoperabilityと混同してはならない。

### 5.2.3 Empirical conversion cell

Aを含むempirical試験では、§5.1のspeech channelとspeaker/listener population cellを併記する。例えば、Text→Human speech→ASR→TextはS-HA、Text→TTS→Human transcriptionはS-AHに対応する。

formalなT↔Φの結果と、Aを経由するempirical結果を暗黙に平均してはならない。

---

# 6. Benchmark Families

## 6.1 CONFORM — Structural Conformance Suite

- valid sentence
- invalid sentence
- minimal pair
- nesting
- coordination
- scope
- reference
- quotation
- optional argument
- edge cases

## 6.2 KNOWN — Known-world Communication Suite

学習・仕様・教材で十分に扱われた概念構造を用いる。

目的は通常運用でのsemantic fidelityを測ることである。

## 6.3 OPEN — Open-world Compositional Suite

評価時まで**完全な組合せとして提示されていない意味構造**を生成する。

OPENは最低限、次のnovelty classを持つ。

### O1 — Novel Composition

既知の原子概念・関係を新しい組合せで構成する。

### O2 — Novel Structural Depth

既知要素を、未学習または低頻度の入れ子深度・scope構造で構成する。

### O3 — Defined Novel Primitive

新しい原子概念 \(x\) を、言語外のgroundingまたは明示定義によって一度導入し、その後に既知規則と合成する。

例:

> `dax` = 「赤外線を受けるとだけ起動する仮想センサー種」

その後、

- daxを二つ監視する装置
- daxでない対象だけを追う装置
- 3時間前に作られたdax

などを表現させる。

### O4 — Repeated-use Lexicalization Episode

新概念を一度導入した後、同じ概念を複数回再利用する。

この試験によって、規則的造語、略号、複合語、定義名、述語抽象化等の利点を測定する。

### Complexity Strata

OPEN itemはsemantic graphの規模・関係の入れ子・scope数等によって事前に複雑度stratumへ分ける。少なくとも `low / medium / high` を持つことを推奨する。

C2/C3はitem数の多い簡単な層に支配されないよう、原則としてstratum macro-averageまたは事前規定weightを使用する。意味複雑度の定義・weightはbenchmark versionに固定する。

**"matched known-world performance"の定義（3.1.0追加、C2 NGRで参照）:** OPEN itemの各novelty classおよびcomplexity stratumに対し、同一の意味的複雑度stratum・同一channel・同一CMR primitive構成を持つKNOWN itemの部分集合をmatched setとして事前登録する。matched setはbenchmark version固定時に凍結し、結果確認後の再選定を禁止する（§19.3）。

## 6.4 不可能な課題を作らない

**groundingも定義もない完全に新しい原子概念**は、どの言語でもゼロショット復元できない。

したがって、

> 「未知概念を表現できるか」

とは、原則として

> 「共有済みの意味原子を未知の構造で合成できるか」

または

> 「新しい原子概念を一度定義した後に規則的に再利用できるか」

を意味する。

この区別をしないbenchmarkは禁止する。

## 6.5 ROBUST — Perturbation Suite

- irrelevant context
- surface reordering where licensed
- spacing variation
- punctuation variation
- speech noise
- speaker variation
- typo / transcription noise
- adversarial but valid embedding

## 6.6 VERIFY — Verification Error Suite

最低カテゴリ:

1. syntax
2. arity
3. type
4. reference
5. scope
6. logical inconsistency
7. unit/dimension
8. temporal inconsistency
9. selectional constraint
10. valid metaphor / nonliteral expression where profile permits
11. unusual but valid statement

正常文・意図的異常文の双方を含める。

## 6.7 LEARN — Human Acquisition Suite

- fixed training budget
- matched curriculum quality
- matched concept count
- delayed retention
- comprehension and generation

## 6.8 AUDIT — Reasoning Audit Suite

- valid inference
- hidden assumption
- invalid scope shift
- premise substitution
- contradiction
- type misuse
- plausible but invalid inference

## 6.9 SPEECH — Spoken Communication Suite

- clean speech
- unfamiliar speaker
- moderate noise
- multiple speaker populations / listener populations
- connected speech

各試行は§5.1の音声チャネル、およびspeaker/listener population cellを事前登録する。同一itemを複数channelで実施する場合も結果はchannel別に保持し、channelを跨いだ暗黙の平均を作らない。

## 6.10 INTERACT — Interactive Repair Suite（3.1.0新規）

C5測定用のbenchmark family。

- **one-shot condition**: encoderは一度だけ発話し、decoderは追加質問できない。
- **interactive condition**: decoderは、規定されたturn数上限内で明確化要求（clarification request）を発話でき、encoderはそれに応答できる。
- 意味課題自体はKNOWN/OPENと共有してよいが、条件（one-shot / interactive）をitemごとに事前登録する。
- 明確化要求の発話も§8.3.2のtransmission cost vectorで計測し、総コストへ算入する（「聞き返しはタダ」にしない）。
- 音声モダリティでinteractive conditionを実施する場合、turnごとのspeaker/listener channelおよびpopulation cellを§5.1に従い記録する。

## 6.11 BOUNDARY — Instruction–Data Boundary Suite（3.1.0新規）

V3測定用のbenchmark family。

- **embedded literal data**: 引用・リスト・自由記述領域などデータとして解釈されるべき位置に、構文上は命令・述語・制御構造に類似した文字列を埋め込む。
- **legitimate command position**: 同じ文字列が、実際に構文上の命令位置に置かれた場合を対照条件として含める。
- verifierまたはparserが、埋め込み文字列を誤って特権的に解釈した件数を記録する（§9 V3）。
- benchmarkはlanguage-author非依存の第三者またはadversarial generatorによる項目を含めることが望ましい（§19.2に準ずる）。

## 6.12 不可能な課題を作らない（再掲・拡張）

INTERACT/BOUNDARYについても§6.4と同様の原則が適用される。encoderとdecoderが共有していない規約（未定義の明確化プロトコル、未定義の特権構文マーカー）をゼロショットで解決させる課題を作ってはならない。使用可能な明確化発話の形式、およびデータ/命令の構文的区別手段は、言語仕様として事前に定義されていなければならない。

---


## 6.13 CROSSMODAL — Text–Speech Interoperability Suite（3.3.0新規）

X1–X4測定用のbenchmark family。

最低限、次を含む。

1. **paired canonical surfaces** — 同一CMR/neutral structureからcanonical textとcanonical phonological formを生成する。
2. **text→phonology→text** — canonical conversionの双方向round-trip。
3. **phonology→text→phonology** — 逆方向round-trip。
4. **surface-only variation** — 空白・句読点・Unicode normalization・許容されるorthographic variant等、意味を変えない差を含める。
5. **semantic-critical distinction** — negation、scope、quotation、reference、number/unit、modality等、音声化時に失うと意味が変わるfeatureを含める。
6. **empirical acoustic transfer** — Required speech channel/population cellで、human speech / TTS / ASR / human transcriptionを含む条件を実施する。
7. **adversarial cross-modal pairs** — textでは区別できるが音韻上衝突しやすい、または音韻では区別できるが表記規則で混同しやすいpairを含める。

CROSSMODAL benchmarkは**表層文字列一致率をprimary scoreとしてはならない**。literal transcription accuracy、character edit distance、phoneme edit distance等はdiagnosticとして報告してよいが、X1–X3の成功判定はmodality-neutral structure/CMRで行う。

意味を保持した音声化が仕様上不可能なitemを黙って除外してはならない。profileが事前にsemantic coverage subspaceを限定していない限り、そのitemはformal expressibility failureとして扱う。


# 7. F領域 — Formal Integrity

## F1. Structural Determinacy — SD

正例集合 \(B^+\)、負例集合 \(B^-\) に対し、

\[
U =
\frac{|\{s\in B^+: |T(s)|=1\}|}{|B^+|}
\]

\[
R =
\frac{|\{s\in B^-: |T(s)|=0\}|}{|B^-|}
\]

を報告する。

標準品質値:

\[
q_{F1}=\sqrt{UR}
\]

UとRは「異なる方向の誤りに対する頑健性」という異なる性質の必要条件であり、どちらか一方が0なら言語として破綻的欠陥があるとみなすべきだが、測定ノイズによる一時的な低下まで過度に punishする調和平均は適さないため、§1.6の基準により**幾何平均**を採用する。

補助値:

- ambiguous parse rate
- valid parse failure rate
- false acceptance rate

probabilistic parse entropyは公式確率モデルがある場合のみ診断値として使用する。

## F2. Canonical Round-trip Integrity — CRI

parser \(P\)、unparser \(U\)、AST canonicalizer \(C^A\) に対し、

\[
q_{F2}=
\frac1N\sum_s
\mathbf 1
[
C^A(P(U(P(s))))=C^A(P(s))
]
\]

を用いる。

source formattingの完全一致は要求しない。

F2は原則として同一modality内のcanonical round-tripを扱う。Text↔Phonological Surfaceを跨ぐround-tripは§11A X2で評価し、F2だけを根拠にcross-modal interoperabilityを主張してはならない。

## F3. Semantic Canonical Fidelity — SCF

言語表現 \(s\) の標準意味解析を \(S(s)\)、gold CMRを \(G(s)\) とする。

\[
q_{F3}=
\frac1N\sum_s
\mathbf 1[S(s)\equiv G(s)]
\]

partial semantic scoreが必要な場合は§4.4を併記する。

## F4. Independent Implementation Agreement — IIA

独立実装 \(P_1,\dots,P_J\) に対し、

\[
q_{F4}=
\frac1N\sum_s
\mathbf 1[
C^A(P_1(s))=\cdots=C^A(P_J(s))
]
\]

意味実装についても同様にsemantic agreementを報告する。

同一libraryのwrapperを独立実装として数えてはならない。

---

# 8. C領域 — Semantic Communication & Generativity

## C1. Known-world Semantic Fidelity — KSF

意味 \(M\) をencoderが言語表現 \(E\) にし、decoderが \(\hat M\) を復元する。

各required channelについて、

\[
F_{known}=\mathbb E[F_s(M,\hat M)]
\]

を主要値とする（\(F_s\)は§4.4の規約に従う）。

exact-equivalence benchmarkでは、

\[
F_{known}=P(\hat M\equiv M)
\]

とする。

Required channel集合を \(\mathcal C\) とし、各channelを同等に満たすことを要求するdefaultでは、

\[
q_{C1}=
\left(
\prod_{c\in\mathcal C}F_{known,c}
\right)^{1/|\mathcal C|}
\]

とする。特定channelを優先するprofileは、評価前にchannel weightを宣言してよい。

AI channelを含む場合、単一modelだけの値をprofile全体のAI性能としてはならない。§21のmodel-family要件に従う。

## C2. Open-world Compositional Generalization — OCG

OPEN benchmark上で、

### Expressibility

\[
E_{open}=
\frac{\text{valid expressions produced}}
{\text{open-world concepts presented}}
\]

### Zero-shot Recoverability

\[
R_{open}=\mathbb E[F_s(M,\hat M)]
\]

### Core score

channel \(c\) ごとに、

\[
q_{C2,c}=\sqrt{E_{open,c}R_{open,c}}
\]

expressibility（生成できたか）とrecoverability（伝わったか）は異なる性質の必要条件であり、片方の一時的低下でもう片方の高さを完全に無効化すべきではないため、幾何平均を用いる（§1.6）。

とし、Required channel集合 \(\mathcal C\) に対して、

\[
q_{C2}=
\left(
\prod_{c\in\mathcal C}q_{C2,c}
\right)^{1/|\mathcal C|}
\]

とする。

### Novelty Generalization Ratio

matched known-world performanceを \(F_{known}^{match}\) とする。matched known-world performanceは§6.3で事前登録されたmatched set（同一complexity stratum・同一channel・同一CMR primitive構成のKNOWN item部分集合）上のfidelityとして定義する。

novelty class/stratumごとに次を適用する。

- matched setが定義できない → `NGR-UNDEFINED`
- 対応するKNOWN itemが5件未満 → `NGR-UNDEFINED`
- \(F_{known}^{match}=0\) → `NGR-UNDEFINED-ZERO-BASELINE`
- それ以外では、

\[
NGR=
\min\left(1,
\frac{R_{open}}{F_{known}^{match}}
\right)
\]

を診断値として報告する。

NGRは「未知構成に移ったときの性能低下」を示す。`NGR-UNDEFINED`を0または1へ補完してはならない。

### 重要

同じ概念に対して複数の正しい表現が存在しても減点しない。

異なるencoderが同じ文字列を作ることは要求しない。

要求するのは、**独立decoderが意味を復元できること**である。

## C3. Constrained Semantic Efficiency Frontier — CSEF

### 8.3.1 目的

同じ意味忠実度なら、より短く・速く・低資源で表現できる言語を高評価する。

ただし、短さによる誤解を許容しない。

### 8.3.2 Transmission Cost Vector

C3は**表現そのものの通信・記号コスト**を測る。人間の理解時間はH2、計算資源はM1で別に測定し、二重計上しない。

表現 \(e\) のtransmission costを、適用可能な成分のvectorとして保存する。

\[
\mathbf c_{tx}(e)=
(L_g,L_b,L_p,T_s)
\]

- \(L_g\): Unicode grapheme clusters
- \(L_b\): transport bytes（digital profile）
- \(L_p\): phonological segments / morae / syllables等の診断長
- \(T_s\): 実発話時間seconds（spoken profile）

「word count」は言語ごとのword定義差が大きいため、標準primary axisにはしない。

profileは評価前にprimary transmission cost axisを固定する。

標準default:

| Profile | Primary C3 cost | Secondary diagnostics |
|---|---|---|
| CR-T | grapheme clusters \(L_g\) | bytes \(L_b\) |
| CR-S | speech duration \(T_s\) | phonological length \(L_p\) |
| AV-M open-world | bytes \(L_b\) | grapheme count |
| IL-A | speech duration \(T_s\) | syllable/mora/segment count |

**既知の限界（3.1.0追記）:** grapheme cluster数を主軸に採用しても、文字体系間の情報密度差（表語文字と音素文字など）は完全には解消されない（Coupé et al. 2019参照）。cross-script比較を含むprofileは、この限界を報告書に明記しなければならない。

この分離により、「同じ意味忠実度なら短い表現を高評価する」という目的を直接実現しつつ、学習容易性・認知時間・CPU性能とのdouble countingを避ける。

### 8.3.3 Cost at Fidelity

各Required channel \(c\) とfidelity threshold \(\tau\) に対して、

\[
C_{\tau,c}=
\inf_{\pi:\,F_c(\pi)\ge\tau}
\mathbb E[c_{tx}(E)]
\]

を定義する。

ここで \(\pi\) は標準化されたencoding policyである。

**空集合規約（3.1.0追加）:** 観測されたどのencoding policyも \(F_c(\pi)\ge\tau\) を満たさない場合、\(\{\pi:F_c(\pi)\ge\tau\}\) は観測範囲内で空となり、\(C_{\tau,c}\) は数学的に未定義（\(\inf\emptyset=+\infty\)）である。この場合、\(C_{\tau,c}\) の値は `UNDEFINED` として報告し、下流のcost score \(q_{cost}\)（§8.3.4）はこれを検知して自動的に0とする。`UNDEFINED` を0と別に記録するのは、「非常に高コストだが到達可能」な場合と「到達不能」な場合を報告上区別するためである。

実験では有限回の候補生成しかできないため、実際には**観測されたPareto frontier**上の最小コストを使用する。

標準threshold:

\[
\tau\in\{0.90,0.95,0.99\}
\]

profileはより厳しいthresholdを指定してよい。

### 8.3.4 Profile-calibrated cost score

各profile/benchmarkはRequired channelごとのcost budget \(B_{\tau,c}\) とshape \(\gamma\) を評価前に固定する。

\[
q_{cost}(C;B,\gamma)=
\begin{cases}
0 & C = \texttt{UNDEFINED}\\[4pt]
\exp\left[
-\ln 2
\left(\dfrac{C}{B}\right)^{\gamma}
\right] & \text{otherwise}
\end{cases}
\]

標準感度分析では、

\[
\gamma\in\{0.5,1,2\}
\]

を確認する。

この変換では、コストが小さいほど連続的に高得点となる。

ただしbudget自体は自然定数ではなく、profile上の工学的・規範的選択である。

### 8.3.5 Semantic Efficiency Curve

一次成果物はscalarではなく、

\[
F(c)
\]

または

\[
C(\tau)
\]

のcurveである。

言語Aが全域で言語Bより低コスト・高忠実度なら、AはBをsemantic-efficiency上Pareto dominateする。

### 8.3.6 一語優遇を禁止する

「1 word < 3 wordsだから高得点」のような採点は禁止する。

実際のcost axisで測定する。

一語でも長ければ高コストであり、複数語でも短ければ低コストである。

### 8.3.7 One-shot efficiency score

Required fidelity threshold集合を \(\mathcal T\) とする。各Required channel \(c\) について、

\[
q_{one,c}=
\left(
\prod_{\tau\in\mathcal T}
q_{cost}(C_{\tau,c};B_{\tau,c},\gamma)
\right)^{1/|\mathcal T|}
\]

とする。

## C3a. Amortized Novel-Concept Cost — ANC

C3の重要な下位試験として、新概念の**繰り返し利用**を評価する。

### Episode

新概念 \(x\) を初回で導入し、その後 \(h-1\) 回再利用する。

encoderは、言語が許すなら、

- 規則的造語
- 定義語
- abbreviation
- compound
- predicate abstraction
- alias

を導入してよい。

### Amortized cost

fidelity \(\tau\) を満たすepisodeについて、

各Required channel \(c\) について、

\[
AC_{\tau,h,c}=
\frac1h
\mathbb E
\left[
\sum_{t=1}^{h}c_{tx}(e_t)
\right]
\]

を測る。

標準horizon:

\[
h\in\{1,3,10,30\}
\]

### Reuse gain

\[
RG_{\tau,h,c}=
1-\frac{AC_{\tau,h,c}}{AC_{\tau,1,c}}
\]

を診断値として報告する。

これにより、規則的で短い新語形成体系は、意味が正しく共有された場合に自然に高いreuse gainを得る。

一方、理解不能な造語はfidelity制約を満たさないため加点されない。

### Reuse efficiency score

profileはRequired channelごとの反復利用用budget \(B_{\tau,h,c}\) を事前固定する。

\[
q_{reuse,h,c}=q_{cost}(AC_{\tau,h,c};B_{\tau,h,c},\gamma)
\]

Required horizon集合を通常、

\[
\mathcal H=\{3,10,30\}
\]

とし、

\[
q_{reuse,c}=
\left(
\prod_{h\in\mathcal H}q_{reuse,h,c}
\right)^{1/|\mathcal H|}
\]

とする。

各Required channel \(c\) について、one-shotとrepeated-useを等重みdefaultで、

\[
q_{C3,c}=\sqrt{q_{one,c}q_{reuse,c}}
\]

とする。Required channel集合に対する最終値は、

\[
q_{C3}=
\left(
\prod_{c\in\mathcal C}q_{C3,c}
\right)^{1/|\mathcal C|}
\]

とする。

closed-world profileや反復概念導入を対象外とするprofileでは、事前宣言により \(q_{reuse,c}\) をN/Aとし、channelごとに \(q_{C3,c}=q_{one,c}\) としてよい。

## C4. Perturbation Robustness — PR

各Required channel \(c\) について、clean condition performanceを \(F_{0,c}\)、perturbation condition \(j\) を \(F_{j,c}\) とする。

\(F_{0,c}=0\) の場合、当該channelのrobustness scoreを0とし、relative retention比は定義しない。

\(F_{0,c}>0\) の場合、relative retentionを、

\[
R_{rel,c}=
\frac1J\sum_{j=1}^J
\min\left(1,\frac{F_{j,c}}{F_{0,c}}\right)
\]

absolute perturbed fidelityを、

\[
F_{pert,c}=\frac1J\sum_{j=1}^JF_{j,c}
\]

とする。

最終品質値は、

\[
q_{C4,c}=\sqrt{R_{rel,c}F_{pert,c}}
\]

relative retention（劣化耐性）とabsolute performance（絶対性能）は異なる性質の必要条件であり、片方だけで高得点になることを防ぎつつ過度な相殺punishmentも避けるため幾何平均を用いる（§1.6）。

とし、Required channel集合について、

\[
q_{C4}=
\left(
\prod_{c\in\mathcal C}q_{C4,c}
\right)^{1/|\mathcal C|}
\]

とする。

これにより、元々低性能な言語が「劣化しなかった」という比率だけで高得点になることを防ぐ。

## C5. Interactive Repair Efficiency — IRE

### 8.5.1 目的

標準名にある "Co-reasoning" は、単発の一方向伝達ではなく、聞き返し・訂正を伴う反復的なやり取りを前提とする。C5はone-shotとinteractive条件のfidelity-constrained costを比較する。

### 8.5.2 測定手続き

INTERACT benchmark（§6.10）のone-shot条件とinteractive条件について、同一の意味課題集合・同一fidelity threshold \(\tau\) に対する到達コストを求める。 one-shot cost \(C_{\tau,c}^{one\text{-}shot}\) は、このINTERACT one-shot条件上でC3と同じcost-at-fidelity手続きにより算出する。別のitem setで得たC3値を流用してはならない。

interactive条件では、encoder発話・decoder明確化要求・encoder応答をすべて累積transmission costへ含める。

\[
C_{\tau,c}^{interactive}=
\inf_{\pi:\,F_c(\pi)\ge\tau,\ \mathrm{turns}\le T_{max}}
\mathbb E\left[\sum_t c_{tx}(e_t)\right]
\]

turn数上限 \(T_{max}\) は評価前に固定する。到達不能な場合はC3と同じ`UNDEFINED`規約（§8.3.3）に従う。

### 8.5.3 Interactive Repair Gain

one-shotとinteractiveの双方がdefinedかつ \(C_{\tau,c}^{one\text{-}shot}>0\) の場合、

\[
IRG_{\tau,c}=
1-\frac{C_{\tau,c}^{interactive}}{C_{\tau,c}^{one\text{-}shot}}
\]

とする。

未定義ケースは数値へ補完せず、次の診断状態を報告する。

| One-shot | Interactive | IRG status |
|---|---|---|
| defined, cost > 0 | defined | numeric IRG |
| `UNDEFINED` | defined | `ONE-SHOT-UNREACHABLE` |
| defined | `UNDEFINED` | `INTERACTIVE-UNREACHABLE` |
| `UNDEFINED` | `UNDEFINED` | `UNREACHABLE-BOTH` |
| defined, cost = 0 | any | `IRG-UNDEFINED-ZERO-BASELINE` |

正の数値IRGは対話が通信コストを下げたことを、負の値は対話オーバーヘッドが利益を上回ったことを示す。`ONE-SHOT-UNREACHABLE`は、one-shotでは到達不能だったfidelityへinteractive条件で到達できた重要な成功状態であり、恣意的に+1等へ写像してはならない。

### 8.5.4 Repair efficiency score

profileはRequired fidelity threshold集合 \(\mathcal T_I\) を事前固定する。defaultはC3と同じ、

\[
\mathcal T_I=\{0.90,0.95,0.99\}
\]

とする。

各Required channel \(c\) について、

\[
q_{C5,c}=
\left[
\prod_{\tau\in\mathcal T_I}
q_{cost}\left(
C_{\tau,c}^{interactive};
B_{\tau,c}^{interactive},
\gamma
\right)
\right]^{1/|\mathcal T_I|}
\]

とする。`UNDEFINED`なthresholdは§8.3.4により当該\(q_{cost}=0\)となる。

Required channel集合について、

\[
q_{C5}=
\left(
\prod_{c\in\mathcal C}q_{C5,c}
\right)^{1/|\mathcal C|}
\]

とする。

interactive条件を仕様上サポートしない言語では、profileの事前宣言によりC5全体をN/Aとしてよい。ただし当該認証結果を無条件に "interactive co-reasoning language" と表示してはならない。

### 8.5.5 turn数と診断値

fidelity thresholdごとに、少なくとも以下を必須報告する。

- fidelity到達までの平均turn数
- clarification request 1回あたりの平均cost
- \(T_{max}\) 到達でもthreshold未達だった割合
- §8.5.3のIRG status分布
- 音声の場合はturnごとのspeech channel/population構成

# 9. V Module — Verification

## V1. Static Constraint Detection Quality — SCDQ

error category \(k\) ごとに、

\[
Precision_k=\frac{TP_k}{TP_k+FP_k}
\]

\[
Recall_k=\frac{TP_k}{TP_k+FN_k}
\]

\[
F1_k=\frac{2\,Precision_k\,Recall_k}{Precision_k+Recall_k}
\]

を用いる。

**未定義ケース規約（必須）:** 

| ケース | 規約 |
|---|---|
| \(TP_k+FP_k=0\) | Precisionは未定義。\(F1_k:=0\)。件数を報告する。 |
| \(TP_k+FN_k=0\) | 当該categoryにpositive goldが存在しないため、benchmark/category設計エラーとして当該categoryをmacro-F1から除外し、除外理由を報告する。 |
| Precision=Recall=0 | \(F1_k:=0\)。 |

\[
q_{V1}=\frac1K\sum_kF1_k
\]

ここで\(K\)は上記規約により有効と判定された事前登録category数である。

category別値を隠してmacro-F1だけを報告してはならない。

**Post-detection Repair Cost（診断値）:** V1で検出されたエラーについて、実際にH module被験者またはAI channelが修復に成功した率と、修復に要した追加コスト（時間・追加トークン・追加turn）を診断値として併記する。検出精度が高くても修復コストが高ければ実用上の価値は限定的である。この診断値は\(q_{V1}\)やdomain scoreには算入しない。

## V2. Formal Assurance & Critical Failure Rate — FACF

形式保証の証拠レベルはordinalであり、連続scoreへ無理に変換しない。

| Level | 内容 |
|---|---|
| A0 | 安全性主張なし |
| A1 | 非形式的仕様 |
| A2 | 形式意味論 + conformance tests |
| A3 | 主要soundness theorem |
| A4 | machine-checked proof |
| A5 | machine-checked proof + independent replication |

critical invalid itemのうちverifierが誤って受理した数を \(FA_{critical}\) とし、

\[
FAR_{crit}=\frac{FA_{critical}}{N_{critical}}
\]

として報告する。

実験的品質値:

\[
q_{V2}=1-FAR_{crit}
\]

Evidence LevelはGateとして扱う。

## V3. Instruction–Data Boundary Integrity — IDBI（3.1.0新規）

### 9.3.1 目的

AI-first profile（AV-M）や人間–AI共推論用途では、言語の構文が「データとして解釈されるべき内容」と「命令・制御構造として解釈されるべき内容」を確実に区別できるかは、論理的無矛盾性（V1/V2）とは独立した安全性属性である。埋め込まれた文字列が構文上の特権的位置（コマンド、述語、制御構造）として誤って解釈される脆弱性は、いわゆるindirect prompt injection的な問題に相当する。

**限界の明示（必須）:** V3が満たされることは、構文的にdataがcommandへ昇格しないことを評価するが、AIエージェントがdataフィールドの意味内容（自然言語の指示文等）に基づいて行動を変える社会工学的・semantic-injectionリスクまで保証しない。この限界をV3を主張する全報告書に明記する。

### 9.3.2 測定手続き

BOUNDARY benchmark（§6.11）を用い、データ位置（引用・自由記述領域など）に埋め込まれた、構文上コマンドに類似した文字列を、parser/verifierが誤って特権的に解釈した件数を数える。

境界カテゴリ \(k\)（例: quoted-literal, list-item, free-text field等）ごとに、

\[
BFA_k=\frac{\text{誤って特権解釈された件数}_k}{N_k}
\]

を境界誤認率（Boundary False-Activation rate）として報告する。

対照条件として、同一文字列が正規の命令位置に置かれた場合の正しい受理率も報告し、「データ位置での拒否」と「命令位置での受理」が両立していることを確認する（一方だけを満たす実装は、単に全てを拒否またはすべてを受理しているだけの可能性があるため）。

### 9.3.3 品質値

\[
q_{V3}=1-\max_kBFA_k
\]

を用いる（最悪カテゴリで評価し、平均への埋没を防ぐ）。

### 9.3.4 Gateとしての扱い

「データと命令を構文的に分離できる」ことを仕様上主張するprofileでは、G4（Safety Claim Integrity, §18.1）の一部として、BOUNDARY core setで所定の \(BFA_k\) 上限を満たすことを要求する。この主張をしないprofileではV3はOptionalとするが、AV-MおよびAI channelを含むCR-T/CR-Sでは強くSHOULDとする。

---

# 10. H Module — Human Usability

## H1. Acquisition Efficiency — AE

訓練時間 \(t\in[0,T]\)、能力score \(A(t)\) に対し、

\[
q_{H1}=\frac1T\int_0^TA(t)dt
\]

を用いる。

補助値:

- \(T_{80}\)
- \(T_{90}\)
- delayed retention
- comprehension/generation split

規則数を学習容易性の直接代理としない。

## H2. Online Processing Efficiency — OPE

matched semantic taskで、

- comprehension fidelity
- response time
- repair count

を測る。

主要raw outputは**fidelity–time frontier**とする。

Dependency distance、open dependency count等は説明変数・診断値であり、working-memory容量そのものではない。

特定統語理論に依存するprojectionは事前登録する。

主要profileは理解fidelity threshold集合 \(\mathcal T_H\) とresponse-time budget \(B^H_\tau\) を事前規定する。

各thresholdでの最小観測response timeを \(T_\tau\) とし、

\[
q^H_\tau=
\exp\left[-\ln2\frac{T_\tau}{B^H_\tau}\right]
\]

到達不能thresholdは0とする。

\[
q_{H2}=
\left(
\prod_{\tau\in\mathcal T_H}q^H_\tau
\right)^{1/|\mathcal T_H|}
\]

を標準品質値とする。raw fidelity–time frontierは必ず併記する。

## H3. Human Auditability — HA

valid/invalid inferenceのsignal-detection taskを用いる。

\[
d'=z(H)-z(F)
\]

を主要感度指標とする。

極端率は事前規定した補正を行う。

AUC変換:

\[
AUC=\Phi\left(\frac{d'}{\sqrt2}\right)
\]

を用い、chance levelを0、perfect sensitivityを1へ写像して、

\[
q_{H3}=\operatorname{clip}_{[0,1]}(2AUC-1)
\]

とする。

検出時間とfalse alarm rateも必須報告とする。

---

# 11. P Module — Speech Accessibility（3.2.1改訂）

P1–P3は§5.1のspeech channelとspeaker/listener populationを明示して測定する。異なるchannelまたはpopulation cellを暗黙に混合してはならない。

## P1. Lexical/Boundary Recoverability — LBR

### 11.1.1 P1-formal（S-TT上の形式的性質）

言語のphonological codebookが規範的音素列上で一意分節可能かを確認する。

連続音素列 \(a\) に対し、

\[
USR=
\frac{|\{a:|Seg(a)|=1\}|}{|B_A|}
\]

を測る。

語 \(w\) の使用確率を \(p(w)\)、標準音形を \(\phi(w)\) とする。

\[
HCP=
\sum_{\varphi}
\left[
\left(\sum_{w:\phi(w)=\varphi}p(w)\right)^2-
\sum_{w:\phi(w)=\varphi}p(w)^2
\right]
\]

\[
q_{P1,formal}=\sqrt{USR(1-HCP)}
\]

これはS-TT上の形式的性質であり、実際の人間・AI知覚下でのrecoverabilityを保証しない。

### 11.1.2 P1-empirical（channel・population cell別の経験的boundary / lexical recovery）

Required empirical speech channel \(c\in\mathcal C_S\setminus\{\mathrm{S\!\!\!-TT}\}\) ごとに、§5.1.3のspeaker population \(g_s\)、listener population \(g_l\)、音響条件 \(a\) のcellを保持したまま、gold token boundary列・gold lexical item列に対する実際の復元を測る。

**Boundary Recovery F1:** 各cellについて、benchmark内のcandidate boundary positionsをpoolし、gold boundary event集合を \(B_{g_s,g_l,a,c}\)、listenerが復元したboundary集合を \(\hat B_{g_s,g_l,a,c}\) とする。boundary precision/recallから、

\[
BRF_{g_s,g_l,a,c}=F1(B_{g_s,g_l,a,c},\hat B_{g_s,g_l,a,c})
\]

を求める。予測boundaryが0件ならF1を0とする。gold boundaryがcell全体で0件になるbenchmarkは禁止し、発生した場合は`INVALID-SPEECH-BENCHMARK-CELL`としてscoreを算出しない。これによりboundaryless item上のfalse positiveもpoolされたprecisionへ反映される。

**Lexical Recovery Accuracy:** gold lexical token列とbenchmark固定のsequence alignment ruleで対応付けた復元列について、cellごとに、

\[
LRA_{g_s,g_l,a,c}=
\frac{\text{correct aligned lexical tokens}}
{\text{gold tokens + penalized insertions according to the fixed rule}}
\]

を用いる。挿入・脱落・置換の扱いはbenchmark versionで固定し、結果確認後に変更してはならない。

各cellの品質値は、boundary recoveryとlexical identity recoveryを異なる必要条件として、

\[
q_{P1,cell}=\sqrt{BRF_{g_s,g_l,a,c}\,LRA_{g_s,g_l,a,c}}
\]

とする。

channel値は§11.3.2と同様、標準defaultでは事前登録されたspeaker population × listener population × acoustic conditionのcell macro-averageとする。

\[
q_{P1,empirical,c}=
\frac{1}{|\mathcal G^S_c|\,|\mathcal G^L_c|\,|\mathcal A_c|}
\sum_{g_s,g_l,a}q_{P1,cell}
\]

不均等weightを用いる場合は評価前に固定する。

実測lexical confusion matrix、pairwise confusion probability、phoneme confusion等はcell/channel別の診断値として必須報告するが、P3との二重計上を避けるためP1 scoreへ追加のsemantic/word-recovery成分として重複加算しない。

Required empirical channel集合 \(\mathcal C_S^E=\mathcal C_S\setminus\{\mathrm{S\!\!\!-TT}\}\) に対して、

\[
q_{P1,empirical}=
\left(
\prod_{c\in\mathcal C_S^E}q_{P1,empirical,c}
\right)^{1/|\mathcal C_S^E|}
\]

とする。§5.1.5により \(|\mathcal C_S^E|\ge1\) をSpeech Accessibility認証の条件とする。

### 11.1.3 統合スコア

\[
q_{P1}=\sqrt{q_{P1,formal}\cdot q_{P1,empirical}}
\]

形式的保証と経験的到達は異なる必要条件であり、一方が0なら統合値も0とする。component値を必ず別々に報告し、統合値だけを提示してはならない。

## P2. Articulatory Accessibility — AA

### 11.2.1 スコープ

P2は**人間speakerの調音容易性**を測る。したがってspeakerがHumanであるS-HH / S-HAにのみ適用される。listenerがHumanかAIかはP2のconstructではないため、同じproduction sampleをS-HH/S-HA用に共有した場合、それを二重に人数・trial数へ算入してはならない。

AI speaker（S-AH / S-AA）のTTS品質はP2へ含めない。Required speech channelにhuman speakerが存在しないprofileではP2=N/Aとする。

### 11.2.2 測定

複数human speaker population \(g_s\) に対して、少なくとも、

- phoneme accuracy
- word production accuracy
- production latency
- repair count

を測る。

各群の事前規定performance scoreを \(a_{g_s}\) とし、

\[
q_{P2}=\frac1G\sum_{g_s}a_{g_s}
\]

を基本macro scoreとする。各成分から\(a_{g_s}\)を構成する規則はprofile calibrationで事前固定する。「CVだから1.0」のような理論点は与えない。

### 11.2.3 AI音声合成診断値

AI speaker channel（S-AH / S-AA）が**Required**の場合、そのcanonical realizationがphonological codebookに適合する割合（synthesis conformance rate）を**必須診断値**として報告する。AI speaker channelがOptionalまたは未評価の場合、この診断値はMAYとする。

この値はP2 core scoreへ算入しない。

## P3. Spoken Intelligibility — SI

### 11.3.1 目的とP1との分業

P3は最終的な**semantic intelligibility**を測る。P1がboundary/lexical recoveryをscore化するため、P3のword recoveryは診断値としてのみ報告し、P3 core scoreへ再度入れない。

### 11.3.2 Speaker × Listener population matrix

Required empirical speech channel \(c\in\mathcal C_S^E\) について、speaker population/system family集合を \(\mathcal G^S_c\)、listener population/system family集合を \(\mathcal G^L_c\)、音響条件集合を \(\mathcal A_c\) とする。

- Human side: L1群等の事前登録population
- AI side: 独立model familyを基本単位とする

意味復元accuracyまたはgraded semantic fidelityを \(A_{g_s,g_l,a,c}\) とする。

標準defaultはcell macro-average:

\[
q_{P3,c}=
\frac{1}{|\mathcal G^S_c|\,|\mathcal G^L_c|\,|\mathcal A_c|}
\sum_{g_s\in\mathcal G^S_c}
\sum_{g_l\in\mathcal G^L_c}
\sum_{a\in\mathcal A_c}
A_{g_s,g_l,a,c}
\]

とする。

population cellを不均等weightにする用途では、評価前に \(w_{g_s,g_l,a,c}\) を固定し、

\[
q_{P3,c}=\sum w_{g_s,g_l,a,c}A_{g_s,g_l,a,c},\qquad \sum w=1
\]

としてよい。

Required channel全体では、

\[
q_{P3}=
\left(
\prod_{c\in\mathcal C_S^E}q_{P3,c}
\right)^{1/|\mathcal C_S^E|}
\]

とする。

S-HHではspeaker L1群とlistener L1群を別軸にしなければならない。単一の\(g\)へ潰してはならない。

### 11.3.3 AI channel要件

S-HA/S-AAのAI listener、およびS-AH/S-AAのAI speakerをscoreへ含める場合、§21のmodel-family要件を適用する。原則として少なくとも3独立familyを用い、family macro-averageをpopulation dimensionへ反映する。満たせない場合は`LIMITED-MODEL-COVERAGE`と表示する。

### 11.3.4 report要件

必ず次を個別報告する。

- \(q_{P3,c}\) channel別値
- speaker population × listener population cell値または十分な要約
- acoustic condition別値
- semantic recovery（P3 score対象）
- word/token recovery（診断値、P3 score非算入）
- AI family coverage（該当時）

人間listenerとAI listener、または異なるpopulation roleを単一値へ暗黙に混合してはならない。


# 11A. X Module — Modality Interoperability（3.3.0新規）

本Moduleは、テキストと音声が個別に高性能であることと、両者が**同じ意味を保って相互変換可能であること**を区別する。

P Moduleは主にspoken surfaceそのもののaccessibility/intelligibilityを測る。X Moduleは、Text SurfaceとPhonological/Acoustic Surfaceの間を移動した際の**cross-modal invariance**を測る。

## X1. Formal Cross-Modal Equivalence — FCME

### 11A.1.1 目的

canonical Text Surfaceとcanonical Phonological Surfaceが、同一のmodality-neutral structureおよびgold CMRへ収束することを検証する。これはTTS/ASR、人間の発音・聴取を含まないformal propertyである。

CROSSMODAL item \(i\) のgold CMRを \(M_i\)、neutral source structureを \(z_i\)、canonical textを \(t_i=G_T(z_i)\)、canonical phonological formを \(\phi_i=G_\Phi(z_i)\) とする。

neutral-structure agreementを、

\[
A_{X1}=\frac1N\sum_i
\mathbf 1[C^A(N_T(t_i))=C^A(z_i)=C^A(N_\Phi(\phi_i))]
\]

semantic correctnessを、

\[
S_{X1}=\frac1N\sum_i
\mathbf 1[\mu_T(t_i)\equiv M_i\ \land\ \mu_\Phi(\phi_i)\equiv M_i]
\]

とする。ここで \(\mu_m\) はsurface \(m\) の意味解析をCMRへ写すversion-fixed mappingである。

標準品質値は、

\[
q_{X1}=\sqrt{A_{X1}S_{X1}}
\]

とする。neutral structureの一致とsemantic correctnessは異なる必要条件であるため幾何平均を用いる（§1.6）。component値は必ず別々に報告する。

### 11A.1.2 Unsupported / undefined

あるgold meaningが一方のsurfaceで表現不能な場合、そのitemを結果確認後に除外してはならない。事前登録されたcoverage subspace外なら`N/A-SUBSPACE`、内ならfailureとして数える。

`UNDECIDED` semantic equivalenceは成功に数えない。

## X2. Cross-Modal Semantic Round-trip Integrity — CMSRI

### 11A.2.1 目的

Text→Phonology→TextおよびPhonology→Text→Phonologyの往復で、**surface stringではなく意味が保持されること**を測る。

formal conversion operatorは§5.2.1の \(K_{T\rightarrow\Phi}\), \(K_{\Phi\rightarrow T}\) を用いる。

Text始点について、

\[
R_T=\frac1N\sum_t
\mathbf 1[
\mu_T(t)\equiv
\mu_T(K_{\Phi\rightarrow T}(K_{T\rightarrow\Phi}(t)))
]
\]

Phonological始点について、

\[
R_\Phi=\frac1N\sum_\phi
\mathbf 1[
\mu_\Phi(\phi)\equiv
\mu_\Phi(K_{T\rightarrow\Phi}(K_{\Phi\rightarrow T}(\phi)))
]
\]

とする。

\[
q_{X2}=\sqrt{R_T R_\Phi}
\]

とし、双方向を異なる必要条件として幾何平均する。

### 11A.2.2 Canonicalization rule

次はfailureではない。

- whitespaceが変わる
- punctuation styleがcanonical formへ変わる
- Unicode normalizationが変わる
- orthographic variantがcanonical spellingへ統一される
- speech側のprosodic/structural markerがtext側の異なる記号表現へ正規化される

ただし、negation、scope、quotation、reference binding、number/unit、modality等のsemantic featureが失われた場合はfailureである。

literal surface equalityは診断値として報告してよいが、標準の \(q_{X2}\) には算入しない。

中間または最終surfaceがparser-invalid、変換operatorが未定義、またはsemantic equivalenceが`UNDECIDED`となったitemはround-trip failureとして数える。事前登録されたcoverage subspace外のみ`N/A-SUBSPACE`を許す。

### 11A.2.3 Structural diagnostic

意味は同じだがneutral structureが変化する場合を検出するため、\(N_T\), \(N_\Phi\) のround-trip agreementを別diagnosticとして報告することをSHOULDとする。profileが「構造もlossless」と主張する場合はこのdiagnosticをGateへ昇格してよい。

## X3. Empirical Cross-Modal Transfer Fidelity — ECTF

### 11A.3.1 目的

X1/X2のformal mappingが、実際のhuman speech、TTS、ASR、human transcriptionを介したときにも意味を保持するかを測る。

X3はP3と異なり、単にspoken meaningが聞き取れるかではなく、**Text→Acoustic SpeechおよびAcoustic Speech→Textという変換タスクを明示的に実行する。**

### 11A.3.2 Direction別fidelity

Required empirical speech channel/population cell \(c\) ごとに、Text→Acoustic Speech側を、

\[
F_{T\rightarrow A,c}
=\mathbb E[F_s(M_T,\hat M_{A,c})]
\]

Acoustic Speech→Text側を、

\[
F_{A\rightarrow T,c}
=\mathbb E[F_s(M_A,\mu_T(\hat t_c))]
\]

とする。

- \(M_T\): source textのgold CMR
- \(\hat M_{A,c}\): rendered speechをlistenerが復元したCMR
- \(M_A\): source acoustic utteranceのgold CMR
- \(\hat t_c\): human transcriber / ASR等が生成したtext

生成textがparser-invalidの場合、そのitemの \(F_s\) は0とする。意味を部分的に保持するvalid textは§4.4のgraded fidelityで評価してよい。

channel cellごとに、

\[
q_{X3,c}=\sqrt{F_{T\rightarrow A,c}F_{A\rightarrow T,c}}
\]

Required cell集合 \(\mathcal C_X^{emp}\) に対して、

\[
q_{X3}=
\left(
\prod_{c\in\mathcal C_X^{emp}}q_{X3,c}
\right)^{1/|\mathcal C_X^{emp}|}
\]

とする。

Required empirical cell集合は \(\mathcal C_X^{emp}\subseteq\mathcal C_S\setminus\{\mathrm{S\!\!\!-TT}\}\) とし、X3をRequiredとするprofileでは空集合を禁止する。

「相互変換」を主張する場合、片方向のみを評価してX3を算出してはならない。

### 11A.3.3 Literal transcription diagnostic

次はdiagnosticとして報告してよい。

- character/grapheme edit distance
- word error rate
- phoneme error rate
- canonical spelling recovery rate

しかし、これらをX3 primary scoreとしてはならない。例えば同義のcanonical paraphraseや表記正規化でliteral textが変わっても、CMRが保持されるならsemantic transferは成功し得る。

### 11A.3.4 P3との分業

P3はspoken inputからmeaningへのintelligibilityを測る。X3はsurface変換タスクを通じた双方向transferを測る。同じtrialを共有してよいが、同じraw outcomeをP3とX3へ無批判に二重計上してはならない。

profileがP3とX3の両方をCLQI-3へ含める場合、benchmark trialの共有率とmetric correlationを必須報告し、§22でX3除外時のsensitivity analysisを行う。

## X4. Cross-Modal Conversion Overhead — CCO

### 11A.4.1 位置づけ

相互変換が可能でも、大量の補助発話、手修正、特殊なverbalization、長い変換待ち時間が必要なら実用性は低下する。しかしhuman timeはH2、machine resourceはM1、surface transmission costはC3ですでに測るため、X4を無条件にscore化するとdouble countingが生じる。

したがってX4は**標準ではdiagnostic**とする。

### 11A.4.2 Overhead vector

同一fidelity threshold \(\tau\) に対して、変換固有のoverheadをvectorで保持する。

\[
\mathbf o_{X,\tau,c}
=(T_{conv},N_{repair},L_{aux},E_{manual},R_{compute})
\]

- \(T_{conv}\): conversion wall-clock latency
- \(N_{repair}\): conversion-specific clarification/repair count
- \(L_{aux}\): 意味保持のため追加されたauxiliary markers / verbalizationのtransmission cost
- \(E_{manual}\): manual correction / editing effort
- \(R_{compute}\): conversion-specific compute resource

各成分はraw unitのまま報告する。

### 11A.4.3 条件付きscore化

profileがX4をscore化する場合は、評価前にprimary overhead axis、budget、\(\gamma\)、およびC3/H2/M1との**overlap exclusion policy**を宣言しなければならない。

\[
q_{X4}=q_{cost}(O_{\tau};B^X_{\tau},\gamma)
\]

等のcalibrationを用いてよいが、同一costをX4と他domainで二重に集約してはならない。overlap exclusion policyがないX4 scalarはCLQI-3へ算入禁止とする。

## 11A.5 X domain score

標準のModality Interoperability domainは、RequiredであるX1–X3のみを用いる。

\[
Q_X=
\prod_{j\in\{X1,X2,X3\}_{required}}q_j^{w_j}
\]

X4はdefaultでは含めない。X4を含めるprofileでは§11A.4.3の条件を満たし、weightsとoverlap exclusion policyを事前登録する。

---

# 12. M Module — Machine Resource Efficiency

## M1. Computational Resource Efficiency — CRE

以下を必須報告する。

- grammar class where meaningful
- worst-case complexity where established
- median time/token
- p95 time/token
- p99 time/token
- peak memory/token
- scaling curve

profile budget \(B_t,B_m\) を用いる場合、

\[
q_t=\exp\left[-\ln2\frac{T_{p95}}{B_t}\right]
\]

\[
q_m=\exp\left[-\ln2\frac{M_{p95}}{B_m}\right]
\]

\[
q_{M1}=\sqrt{q_tq_m}
\]

とする。

計算量classは別Gate/diagnosticとし、`O(n)` を自動的に満点にすることはしない。

---

# 13. D Module — Discourse Coherence（3.1.0新規・Optional）

## D1. Cross-utterance Reference & State Tracking — CRST

### 13.1 目的

C3a（Amortized Novel-Concept Cost）は「同じ概念を再び呼ぶコスト」を測るが、複数ターンにわたる談話で照応・状態を文脈から正しく復元できるかは別の課題である。実務上の共推論用途は単発の一文ではなく長い対話であることが多いため、3.1.0ではこれをOptional Conditional Moduleとして正式化する（3.0.0のAppendix C「将来課題」からの格上げ）。

### 13.2 測定手続き

N発話からなる談話benchmarkを構成し、談話中で導入された entity・state・以前の新概念（O3/O4で導入されたもの含む）への照応を、decoderが後続発話で正しく復元できるかを測る。

各談話 \(d\)、発話位置 \(t\) について、照応対象の復元fidelity \(F_s(M_t,\hat M_t)\)（§4.4）を求め、

\[
q_{D1}=\mathbb E_{d,t}[F_s(M_t,\hat M_t)]
\]

とする。発話位置間の距離（何ターン前に導入されたか）ごとの性能減衰カーブを診断値として併記する。

### 13.3 Profileへの位置づけ

CR-T/CR-SではOptionalとして推奨する。単発文のみを対象とするprofileではN/Aとしてよい。

---

# 14. E Overlay — Cross-population Equity

## E1. Cross-population Equity — CPE

人間性能metric \(x\) について各population群の平均を \(\mu_g\) とする。

主要raw indicators:

\[
Worst=\min_g\mu_g
\]

\[
Gap=\max_g\mu_g-\min_g\mu_g
\]

\[
Ratio=\frac{\min_g\mu_g}{\bar\mu}
\]

を報告する。

Equityはoverall usabilityと分離する。全群が同じように低性能でも「公平」になり得るため、E1だけで高品質とは判断しない。

少数groupのsampling noiseによりworst-group scoreが不安定になるため、CIまたは階層モデルを併記する。

標準品質値は、overall performanceとは分離した公平性比として、

\[
q_{E1}=\begin{cases}
\operatorname{clip}_{[0,1]}(Ratio), & \bar\mu>0\\
0, & \bar\mu=0
\end{cases}
\]

を用いる。

全群が低性能でも \(q_{E1}\) が高くなり得る問題は、H/P/C領域のabsolute performanceと同時に報告・集約することで扱う。

**代替診断指標:** Atkinson不平等指数

\[
A_\epsilon = 1-\frac{1}{\bar\mu}\left(\frac1G\sum_g\mu_g^{1-\epsilon}\right)^{1/(1-\epsilon)}
\]

（\(\epsilon>0\)、\(\epsilon=1\)では幾何平均を用いる）を診断値として併記することをSHOULDとする。

### 14.1 音声population equityのrole分離

音声由来のE1は、**どのhuman roleの公平性を測るか**を明記する。

- **P2由来 speaker equity:** human speakerを含むS-HH / S-HAから得る。speaker L1/populationを群とする。listener roleはP2に含めない。
- **P3 human-speaker equity:** S-HH / S-HAでspeaker populationを群とし、listener側条件を事前規定してmacro-averageする。
- **P3 human-listener equity:** S-HH / S-AHでlistener populationを群とし、speaker側条件を事前規定してmacro-averageする。
- **S-HH:** human speakerとhuman listenerの双方があるため、speaker-side E1とlistener-side E1を原則別々に報告する。
- **AI listener / AI speakerのpopulation差:** 人間集団のEquityと混同せず、AI-system bias diagnosticとして別報告する。人間L1とのinteractionをE1へ入れる場合は、roleとconditioningを明示する。

異なるroleのE1を単一値へ暗黙に平均してはならない。

# 15. Profile System

## 15.1 CR-T — Human–AI Text Co-reasoning

C3 primary transmission cost: **Unicode grapheme clusters**。UTF-8 bytesをsecondaryとして必須報告する。

Required:

- F1–F4
- C1–C5
- V1–V3
- H1–H3
- M1
- E1

Optional:

- D1

Speech moduleおよびX Modality Interoperability ModuleはN/A。

Required channels:

- HH
- HA
- AH
- AA

## 15.2 CR-S — Human–AI Spoken/Multimodal Co-reasoning

C3 spoken primary transmission cost: **実発話時間seconds**。

CR-Tに加えて、**P1とP3をRequired**とする。P2はRequired speech channelsにhuman speaker channel（S-HHまたはS-HA）が1つ以上含まれる場合にRequiredとする。human speaker channelを含まないAI–AI音声profileではP2をN/Aとし、Speech Accessibility domainは事前登録weightをP1/P3へ再正規化する。この場合「human articulatory accessibilityを評価済み」と表示してはならない。

**X1–X3（Modality Interoperability）もRequired**とする。X4はdiagnostic defaultとする。したがってCR-Sは、音声とテキストを個別に扱えるだけでなく、§11Aに従って両者を意味保持的に相互変換できることを評価する。Text Surfaceを仕様上持たないpurely oral派生profileはXをN/Aとできるが、その場合`multimodal`、`text–speech interoperable`等の表示をしてはならない。

CR-Sは評価前にRequired speech channel集合 \(\mathcal C_S\) を宣言しなければならない。

標準default:

| 主張する用途 | Required \(\mathcal C_S\) |
|---|---|
| 人間同士の音声対話 | S-HH, S-TT |
| 人間–AI音声インターフェース | S-HH, S-HA, S-AH, S-TT |
| AI–AI音声パイプライン | S-AA, S-TT |

profileは用途上の根拠を事前登録して上書きしてよいが、§5.1.5によりS-TTと少なくとも1 empirical channelを含める。

X3の標準Required empirical cell集合は \(\mathcal C_X^{emp}=\mathcal C_S\setminus\{\mathrm{S\!\!\!-TT}\}\) とする。用途上の理由でsubsetへ限定する場合は評価前にmanifestへ宣言し、除外channelについてcross-modal empirical compatibilityを主張してはならない。

宣言されていないchannelについて「検証済み」と表示してはならない。

## 15.3 AV-M — Machine-first Verification

Open-world C3を使用する場合のprimary transmission cost: **transport bytes**。

Required:

- F1–F4
- C1
- C4
- V1–V3
- M1

Required channel:

- AAまたはTT

Open-worldを仕様上サポートすると主張する場合、C2–C3もRequired。対話プロトコルを仕様上サポートすると主張する場合、C5もRequired。

Human/Speech/Equity/Discourseは標準ではN/A。AI音声インターフェースを併用する場合は§5.1・§11・§15.2のspeech channel規定を準用する。**textとspeech/phonological surfaceの双方を外部interfaceとして主張する場合、X1–X2をRequiredとする。実音声/TTS/ASRを介した相互変換まで主張する場合はX3もRequiredとする。**

## 15.4 IL-A — International Auxiliary / Human Language

C3 primary transmission cost: **実発話時間seconds**。文字利用を主要用途とする派生profileはgrapheme axisを追加できる。

Required:

- F1
- C1–C4
- H1–H2
- P1–P3
- X1–X3（標準written surfaceとspoken surfaceの相互運用）
- E1

Required speech channels:

- S-HH
- S-TT

S-HA/S-AH/S-AAはOptionalとするが、含める場合は§5.1.4・§21のAI channel要件に従う。

標準IL-AではX3のRequired empirical cellをS-HHとする。

公式written surfaceを持たないoral-only派生profileではX1–X3をN/Aとできるが、その結果をtext–speech interoperableなIL-Aとして表示してはならない。

Optional:

- F2–F4
- V1–V3
- H3
- M1
- C5
- D1

## 15.5 Closed Ontology Profile

固定語彙・固定意味領域だけを意図する言語は、C2–C3のopen-world部分をN/Aにできる。

ただし、その評価結果を「一般的な共推論言語」「open-world language」として表示してはならない。

**対話的修復を評価しないprofile:** C5をN/Aとした場合、その評価結果を無条件に "interactive co-reasoning language" として表示してはならない。

**音声チャネルを限定評価したprofile:** Required speech channelに含めなかったchannelについて、「AI音声対応」「ASR互換」「人間音声で検証済み」等の表示を行ってはならない。

**cross-modal変換を限定評価したprofile:** X1/X2をN/Aとした場合、「音声とテキストが相互変換可能」「multimodal interoperable」等の一般的表示を行ってはならない。X3未測定の場合は、formal interoperabilityを実音声環境のinteropとして表示してはならない。

---

# 16. Calibration Layer

## 16.1 Raw metricを最優先する

測定値を無理に0–1にすることを禁止する。

以下はそのまま0–1品質値として使用できる。

- exact fidelity
- macro-F1
- round-trip rate
- implementation agreement

一方、

- milliseconds
- bytes
- seconds
- memory

は、profile calibrationが必要である。

## 16.2 Calibration manifest

各profileは、score算出前に以下をversion固定する。

X1–X3のdirection/cell/coverage指定はcost calibrationではなくinteroperability design manifestであり、X4をscore化する場合のみcost axisを追加する。

```yaml
calibration:
  profile_version: ""
  required_speech_channels: []
  modality_interoperability:
    required_formal_directions: ["T->PHI", "PHI->T"]
    required_empirical_speech_channels: []
    semantic_coverage_subspace: "ALL-PROFILE-SUPPORTED"
    x4_scored: false
    x4_overlap_exclusion_policy: null
  cost_axes:
    C3:
      primary_transmission_cost: ""
      secondary_diagnostics: []
      fidelity_thresholds: [0.90, 0.95, 0.99]
      one_shot_budgets: {}
      reuse_budgets: {}
      gamma: 1.0
    C5:
      fidelity_thresholds: [0.90, 0.95, 0.99]
      interactive_budgets: {}
      max_turns: null
      gamma: 1.0
    X4:
      primary_overhead_axis: null
      budgets: {}
      gamma: 1.0
    M1:
      time_budget: null
      memory_budget: null
  floors: {}
  hard_gates: []
```

## 16.3 等重みは価値中立ではない

実証的・政策的根拠がない場合はequal weightingをdefaultにしてよい。

ただし、これは

> 「すべてが科学的に同じ重要度である」

ことを意味しない。

単に、根拠のない差別化を避ける基準選択である。

## 16.4 集約関数選択の記録義務（3.1.0新規）

§1.6の基準に従い採用した集約関数（調和平均か幾何平均か）と、その一文根拠を、calibration manifestに付随するmethods documentへ必須記載する。事後的な集約関数の変更は§19.3のresult-dependent rule change禁止の対象に含まれる。

---

# 17. Aggregation Layer

## 17.1 Domain scores

profileのRequired metrics \(q_j\) を加重幾何平均する。

\[
Q_d=\prod_{j\in d}q_j^{w_j}
\]

\[
\sum_jw_j=1
\]

一つのmetricが0なら、domain scoreは0となる。

**この乗法的集約は、単一の壊滅的欠陥を平均の中に隠さないという利点を持つ一方、測定ノイズによる一時的な0近傍の値にも同じ強さで反応するという脆弱性を持つ。§17.4のConservative CLQIおよび§22の不確実性区間は、この脆弱性を緩和するための必須の対の手続きであり、省略してはならない。**

## 17.2 Primary comparison: Pareto dominance

言語Aが、Required domainすべてでB以上、少なくとも一つでBより良いなら、

\[
A\succ_P B
\]

とする。

可能な限り、単一scoreより先にPareto relationを報告する。

## 17.3 CLQI-3

profile-required domain集合を \(D\) とし、

\[
CLQI3=
100\prod_{d\in D}Q_d^{W_d}
\]

\[
\sum_dW_d=1
\]

とする。

profileが別weightを規定しない場合、

\[
W_d=\frac1{|D|}
\]

をdefaultとする。

Speech Accessibility domainを含むCLQI-3を引用する場合、Required speech channelsおよび主要population coverageを併記しなければならない。

Modality Interoperability domainを含むCLQI-3を引用する場合、Required formal direction、Required empirical speech channel/population coverage、X4のscored/diagnostic状態を併記しなければならない。

## 17.4 Conservative CLQI

bootstrap / posterior replicateごとにCLQI-3を再計算し、5th percentileを

\[
CLQI3_{LCB}
\]

として併記することを推奨する。

小標本で点推定だけ高い評価を抑制するためである。

---

# 18. Certification Layer

## 18.1 Hard Gates

Hard Gateは、連続能力に恣意的境界を作るためではなく、明確な仕様不適合・安全性主張の破綻を扱うために使用する。

### G1 — Benchmark Integrity

benchmark version、test split、評価コード、random seed policyが固定されていること。

### G2 — Structural Claim Integrity

「完全無曖昧」「deterministic grammar」等を主張するprofileでは、core conformance set上で要求条件を満たすこと。

### G3 — Round-trip Claim Integrity

lossless round-tripを主張する場合、core setでF2=1を要求する。

### G4 — Safety Claim Integrity

formal safety / type soundnessを主張する場合、profileが要求するAssurance Levelを満たす。**構文的にデータと命令を分離できると主張する場合、V3のBOUNDARY core setで所定の \(BFA_k\) 上限を満たすことを要求する（§9.3.4）。**

### G5 — Independent Implementation

verification profileで独立実装一致を要求する場合、core setで所定の一致基準を満たす。

### G6 — Speech Channel Claim Integrity

「AI音声対応」「ASR互換」「複数話者対応」等、特定speech channel/populationでの能力を主張するprofileでは、当該channelがRequired setに含まれ、P1–P3のchannel別要件を満たすことを要求する。宣言されていないchannel/populationへの性能主張は禁止する。


### G7 — Modality Interoperability Claim Integrity（3.3.0新規）

「音声とテキストが相互変換可能」「text–speech interoperable」「multimodal lossless conversion」等を主張する場合、当該profileでX1/X2をRequiredとし、CROSSMODAL core setの所定基準を満たさなければならない。

**lossless formal conversion**を主張する場合は、core setで原則 \(q_{X1}=1\), \(q_{X2}=1\) を要求する。一般的なinteroperability claimではprofile calibration manifestのfloorを用いてよい。

実音声、人間、TTS、ASRを含む相互変換性能を主張する場合は、対応するRequired empirical speech channel/population cellでX3を測定しなければならない。

G7はliteral string equalityを要求しない。文字列の完全一致をlossless semantic conversionの必要条件として扱ってはならない。

## 18.2 Profile Floors

人間性能・効率・公平性のような連続量について、SFM-AVLE 3.3.0は**普遍的0.60 floorのような自然法則を設定しない**。

floorはprofile calibration manifestに、用途上の理由とともに事前登録する。

## 18.3 Certification status

- PASS
- CONDITIONAL PASS
- FAIL
- NOT CERTIFIED
- NOT APPLICABLE

Required metricが未測定なら原則 `NOT CERTIFIED`。

---

# 19. Benchmark Gaming Resistance

## 19.1 Procedural hidden generation

OPEN benchmarkは評価時にhidden seedから意味構造を生成することを推奨する。**INTERACT/BOUNDARY/CROSSMODAL benchmark（§6.10, §6.11, §6.13）についても同様にhidden generationを推奨する。**

これにより、既成の模範造語や辞書暗記による高得点化を防ぐ。

## 19.2 Author-independent data

benchmark itemは最低限、

- language-author contributed
- independent evaluator
- procedural/adversarial generator

の複数sourceを含むことが望ましい。**BOUNDARY benchmarkでは特にadversarial generatorによる項目を含むことをSHOULDとする。CROSSMODAL benchmarkでも、language-authorが想定しにくい表記差・音韻衝突・semantic-critical distinctionを含むadversarial pairを第三者generatorから供給することをSHOULDとする。**

## 19.3 Result-dependent rule changesは禁止

次を結果確認後に変更してはならない。

- semantic equivalence
- cost axis
- fidelity threshold
- group definition
- weight
- profile
- exclusion criteria
- **集約関数の選択（調和平均/幾何平均、§16.4）**
- **matched known-world setの定義（§6.3）**
- **Required speech channelsおよびspeech population cellの選定**
- **Required cross-modal directions / empirical cellsの選定（3.3.0追加）**

変更した場合は新しいevaluationとして扱う。

## 19.4 Compression trick対策

巨大辞書や事前共有された一意codeを用いて短く表現する言語は、closed-world C3では高効率になり得る。

しかし、

- H1 acquisition cost
- C2 open-world generalization
- C3a new-concept amortized cost
- **C5 interactive repair efficiency（対話が許されない前提での圧縮辞書は、明確化要求への応答コストで相殺されうる）**

を同時に測ることで、単なるlookup-table最適化を分離する。

---

# 20. Human-study Requirements

- 主要仮説に対するpower analysis
- preregistration
- inclusion/exclusion事前規定
- L1記録
- formal logic経験記録
- prior language exposure記録
- curriculum時間統制
- 教材品質独立査定
- participant-level bootstrap / mixed model

作者本人だけを講師にした条件を一般化してはならない。

---

# 21. AI-study Requirements

必須記録:

- exact model identifier
- provider
- evaluation date
- system prompt
- user prompt template
- few-shot examples
- temperature
- seed where available
- context length
- retry policy

AI評価はモデル更新により変化するため、I/O性能を言語の永続的本質と同一視しない。

公開benchmark contaminationの可能性を報告する。

AI channelをprofile scoreへ含める場合、可能な限り**少なくとも3つの独立model family**を使用し、family macro-averageを用いる。同一系列のminor variantだけでAI robustnessを代表してはならない。利用可能性・費用・安全上の理由で満たせない場合は、その制約を明示し `LIMITED-MODEL-COVERAGE` と表示する。

OPEN/INTERACT/BOUNDARY benchmarkはhidden procedural generationを推奨する。

**音声AIチャネルへの明示適用:** 本節の要件はS-HA/S-AA（AI listener）およびS-AH/S-AA（AI speaker）にも同一の強さで適用する。ASR一種類のみ、またはTTS一種類のみの結果をAI音声性能一般として提示してはならない。model-family要件を満たせない場合は`LIMITED-MODEL-COVERAGE`と表示する。TTSのvoice variationはfamily内設定として記録し、事前登録した集約規則に従う。

**Temporal / Version Drift（3.1.0新規）:** AI channelを含むCore Measure（特にC1、C2、C5、V3）および音声P1-empirical/P3/X3は、可能な範囲で同一benchmarkを異なるモデルバージョン間で再実行し、性能のvarianceを`Temporal Stability`診断値として報告することをSHOULDとする。この値は認証判定には算入しないが、CLQI-3を引用する際は評価日とモデルversionを常に併記しなければならない（§17.3の値がモデル更新後も同一である保証はないことの明示）。

---

# 22. Uncertainty & Sensitivity

## 22.1 Confidence / uncertainty interval

以下に95% intervalを付ける。

- proportions
- learning AUC
- auditability
- group differences
- C3 cost estimates
- **C5 interactive repair gain estimates**
- **P1/P3のchannel・population別推定値**
- X1/X2 component proportions
- X3 channel/population別cross-modal fidelity
- CLQI-3

## 22.2 Sensitivity analysis

最低限、

1. metric weights
2. domain weights
3. cost calibration \(\gamma\)
4. fidelity thresholds
5. exclusion of one metric
6. semantic partial-credit rule
7. **集約関数選択（調和平均↔幾何平均の代替、§1.6・§16.4）**
8. X3をModality Interoperability domainから除外した場合（P3とのshared-trial / correlation感度）
9. X4をscore化するprofileではoverlap exclusion policyの代替

を変化させる。

順位が大きく変化する場合、

> `RANKING-SENSITIVE`

と表示する。

## 22.3 Estimator sensitivity

MI・entropy等の推定法で結論が変わる場合、

> `ESTIMATOR-SENSITIVE`

と表示する。

## 22.4 診断値の必須併記（3.1.0新規）

次はCLQI-3や domain scoreへは算入しないが、報告書には必須で併記する。

- §4.5 Semantic Coverage Matrix
- §9 V1 Post-detection Repair Cost
- §21 Temporal Stability
- §11A X4 Cross-Modal Conversion Overhead（X Module適用時）
- §11A.3.3 Literal transcription diagnostics（X3適用時）
- §11.2.3 AI音声合成診断値（AI speaker channelがRequiredの場合）

これらを省略した報告は `INCOMPLETE-DIAGNOSTICS` と表示する。

---

# 23. Reproducibility Levels

| Level | 要件 |
|---|---|
| R0 | reportのみ |
| R1 | raw data公開 |
| R2 | data + analysis code |
| R3 | locked environment / container |
| R4 | independent replication |
| R5 | independent preregistered replication + hidden benchmark |

正式なVerified claimには少なくともR2を推奨する。

---

# 24. 最小評価レポート

```yaml
sfm_avle:
  version: "3.3.0"
  profile: "CR-S"
  evaluation_date: "YYYY-MM-DD"
  required_speech_channels: ["S-HH", "S-AH", "S-TT"]
  required_cross_modal_directions: ["T->PHI", "PHI->T"]
  required_empirical_cross_modal_channels: ["S-HH", "S-AH"]

leu:
  language_name: ""
  language_version: ""
  grammar_version: ""
  lexicon_version: ""
  semantic_spec_version: ""
  parser_version: ""
  text_parser_version: ""
  text_generator_version: ""
  phonological_parser_version: ""
  phonological_generator_version: ""
  modality_interoperability_spec_version: ""
  verifier_version: ""
  ast_canonicalizer_version: ""
  semantic_canonicalizer_version: ""

channels:
  HH: "REQUIRED"
  HA: "REQUIRED"
  AH: "REQUIRED"
  AA: "REQUIRED"

speech_channels:
  S-HH: "REQUIRED"
  S-HA: "N/A"
  S-AH: "REQUIRED"
  S-AA: "N/A"
  S-TT: "REQUIRED"

core_metrics:
  F1:
    unique_valid_rate: null
    invalid_rejection_rate: null
    q: null
  F2:
    roundtrip_rate: null
    q: null
  F3:
    exact_semantic_fidelity: null
    q: null
  F4:
    implementation_agreement: null
    semantic_implementation_agreement: null
    q: null
  C1:
    known_world_fidelity: null
    q: null
  C2:
    expressibility: null
    open_world_recoverability: null
    novelty_generalization_ratio: null
    ngr_status: null
    q: null
  C3:
    primary_transmission_cost_axis: ""
    cost_at_fidelity:
      "0.90": null
      "0.95": null
      "0.99": null
    amortized_cost:
      h1: null
      h3: null
      h10: null
      h30: null
    q: null
  C4:
    robustness_ratio: null
    absolute_perturbed_fidelity: null
    q: null
  C5:
    thresholds: [0.90, 0.95, 0.99]
    cost_one_shot: {}
    cost_interactive: {}
    interactive_repair_gain: {}
    irg_status: {}
    mean_turns_to_fidelity: {}
    q: null

verification:
  V1:
    macro_f1: null
    undefined_case_counts: {}
    q: null
    post_detection_repair_cost_diagnostic: null
  V2:
    assurance_level: "A0"
    critical_false_acceptance_rate: null
    q: null
  V3:
    boundary_false_activation_rate:
      quoted_literal: null
      list_item: null
      free_text_field: null
    legitimate_command_acceptance_rate: null
    q: null
    social_engineering_caveat_stated: null

H:
  H1:
    acquisition_auc: null
    q: null
  H2:
    fidelity_time_frontier: null
    q: null
  H3:
    d_prime: null
    q: null

speech:
  population_manifest:
    speaker_populations: {}
    listener_populations: {}
    acoustic_conditions: []
  P1:
    formal:
      channel: "S-TT"
      usr: null
      hcp: null
      q_formal: null
    empirical:
      S-HH:
        by_speaker_listener_population: {}
        boundary_recovery_f1: null
        lexical_recovery_accuracy: null
        confusion_matrix_diagnostic: null
        q: null
      S-AH:
        by_speaker_listener_population: {}
        boundary_recovery_f1: null
        lexical_recovery_accuracy: null
        confusion_matrix_diagnostic: null
        q: null
    q_empirical: null
    q_p1: null
  P2:
    scope_note: "human speaker only (S-HH/S-HA)"
    by_speaker_population: {}
    q: null
    ai_synthesis_conformance_diagnostic: null
  P3:
    by_channel:
      S-HH:
        by_speaker_listener_population: {}
        semantic_recovery: null
        word_recovery_diagnostic: null
        q: null
      S-AH:
        by_speaker_listener_population: {}
        semantic_recovery: null
        word_recovery_diagnostic: null
        q: null
    q_p3: null
    ai_model_family_coverage: null

modality_interoperability:
  X1:
    neutral_structure_agreement: null
    semantic_correctness: null
    q: null
  X2:
    text_to_phonology_to_text_semantic_roundtrip: null
    phonology_to_text_to_phonology_semantic_roundtrip: null
    literal_surface_identity_diagnostic: null
    structural_roundtrip_diagnostic: null
    q: null
  X3:
    by_speech_channel_population_cell: {}
    text_to_acoustic_fidelity: null
    acoustic_to_text_fidelity: null
    literal_transcription_diagnostics: {}
    q: null
  X4:
    status: "DIAGNOSTIC"
    conversion_overhead_vector: null
    q: null
    overlap_exclusion_policy: null

machine:
  M1:
    p95_time_per_token: null
    peak_memory_per_token: null
    q: null

discourse:
  D1:
    status: "N/A"
    cross_utterance_fidelity: null
    q: null

equity:
  E1:
    role: null
    source_channel: null
    worst_group: null
    gap: null
    ratio: null
    atkinson_index: null
    q: null

diagnostics:
  semantic_coverage_matrix: null
  temporal_stability: null
  cross_modal_conversion_overhead: null
  literal_transcription_diagnostics: null
  p3_x3_trial_share_and_correlation: null

domains:
  formal_integrity: null
  semantic_communication: null
  verification: null
  human_usability: null
  speech_accessibility: null
  modality_interoperability: null
  machine_efficiency: null
  discourse_coherence: null
  equity: null

pareto:
  dominated_by: []
  dominates: []

clqi3:
  point: null
  ci95: [null, null]
  lower_confidence_bound: null
  ranking_sensitive: null
  estimator_sensitive: null
  incomplete_diagnostics: null

gates:
  G1_benchmark_integrity: "NOT TESTED"
  G2_structural_claim: "NOT APPLICABLE"
  G3_roundtrip_claim: "NOT APPLICABLE"
  G4_safety_claim: "NOT APPLICABLE"
  G5_independent_implementation: "NOT APPLICABLE"
  G6_speech_channel_claim: "NOT APPLICABLE"
  G7_modality_interoperability_claim: "NOT APPLICABLE"

certification: "NOT CERTIFIED"
reproducibility: "R0"
```

# 25. Open-world Benchmarkの推奨実験手順

## 25.1 Phase A — Shared primitives

被験者・AIに、意味原子・基本関係・必要な文法規則を学習させる。

## 25.2 Phase B — Matched known test

学習済み構造に近いknown-world setを測定する。

## 25.3 Phase C — Hidden novel composition

未知の組合せを生成する。

encoderとdecoderは直接通信しない。

encoderは意味刺激だけを見る。

decoderは生成された言語表現だけを見る。

## 25.4 Phase D — Defined novel primitive

新しい原子概念を言語外groundingで一度導入する。

その後、未知の組合せに使用させる。

## 25.5 Phase E — Reuse episode

同一新概念を複数回参照する。

encoderは必要なら短い名称を導入できる。

初回定義コストも必ず総コストに含める。

## 25.6 Phase F — Cost constraint

同じconcept setについて複数のcommunication budgetを設定し、fidelity–cost frontierを推定する。

これにより、

> 正確だが長い

と

> 同じくらい正確で短い

を区別できる。

## 25.7 Phase G — Interactive repair episode（3.1.0新規）

同じconcept setをone-shot条件とinteractive条件の両方で実施する。interactive条件ではdecoderにturn数上限内での明確化要求を許可し、encoderは応答する。全turnのtransmission costを累積し、§8.5のIRGを算出する。

## 25.8 Phase H — Boundary probing

V3測定のため、データ位置に埋め込まれた疑似命令文字列と、同一文字列が正規の命令位置に置かれた対照条件を、language-author非依存の生成者によって作成し、parser/verifierへ提示する。

## 25.9 Phase I — Speech channel matrix probing

音声モダリティを評価するprofileでは、音声で実施する課題を§5.1のRequired speech channelごとに独立して実施する。S-HHではspeaker population × listener populationを交差させ、S-HA/S-AH/S-AAでは人間populationとAI model familyを対応するroleへ割り当てる。同一意味課題でもchannel/population cellを混合しない。S-TTはP1-formal検証専用の規範パイプラインとして扱う。

---


## 25.10 Phase J — Cross-modal interoperability probing（3.3.0新規）

Text Surfaceとspoken/phonological surfaceの双方を持つprofileでは、CROSSMODAL benchmarkを用いて次を順に実施する。

1. **Formal paired generation:** 同一neutral structure/CMRからTとΦを生成しX1を測る。
2. **Formal bidirectional round-trip:** T→Φ→T、Φ→T→ΦでX2を測る。
3. **Empirical conversion:** Required speech channel/population cellごとにText→Acoustic SpeechおよびAcoustic Speech→Textを実施しX3を測る。
4. **Overhead logging:** repair、auxiliary verbalization、manual correction、conversion latency等をX4 vectorとして記録する。

Phase Jではliteral text equalityをprimary success criterionにしてはならない。canonicalizationによる表記変化を許し、CMR/neutral structureの保存を判定基準とする。


# 26. 造語・語彙生成能力の解釈

SFM-AVLE 3.3.0は「造語能力score」という独立の形式特性を置かない。

理由:

1. 一語形成を優遇すると言語類型バイアスになる。
2. 造語可能でも他者に意味が分からなければ通信価値がない。
3. 複合述語や句による表現も同じ機能を実現できる。
4. 本当に重要なのはopen-worldでの意味一般化と通信コストである。

したがって、規則的な語形成体系は、

- C2で未知概念が復元される
- C3で短いcostを達成する
- C3aで反復利用時のamortized costが下がる
- **C5で対話的修復コストが下がる（明確化要求への応答が短く済む）**
- H1で規則を学習できる

という結果を通して評価される。

音声モダリティでも同様に、P1-empiricalのboundary/lexical recoveryとP3のsemantic intelligibilityを通して機能的効果を測り、音韻符号設計の美しさ自体は加点しない。

この方式は、特定言語の設計思想を直接採点せず、**有用な効果だけを採点する**。

---

# 27. SFM-AVLE 2.xからの主要変更（3.0.0時点、再掲）

## 27.1 固定16指標設計を廃止

Core + Conditional Modulesへ変更した。

## 27.2 Open-world評価を中核化

未知構成概念のzero-shot encode/decodeをCore Measureに昇格した。

## 27.3 Semantic Efficiency Frontierを導入

単なるbits/sや表現長ではなく、意味忠実度制約下のcost frontierを評価する。

## 27.4 Amortized Novel-Concept Costを導入

規則的造語や短い概念名の真の運用上の利点を、初回定義を含む反復通信コストとして評価する。

## 27.5 語形成様式を直接採点しない

造語・複合語・句・略号を同じ機能的基準で比較する。

## 27.6 Universal domain floorを廃止

人間性能に恣意的な普遍floorを設定せず、profile calibrationへ移した。

## 27.7 Pareto comparisonを標準出力化

CLQIだけでなく、どの言語がどの領域で支配的かを表示する。

## 27.8 Conservative CLQIを追加

不確実性を反映したlower-bound scoreを併記できるようにした。

## 27.9 Costをvectorとして保持

文字数・発話時間・認知時間・bytes・CPUを最初から一つの疑似量へ潰さない。

---

# 27B. SFM-AVLE 3.0.0から3.1.0への変更（再掲）

## 27B.1 未定義ケースの明文化

§4.4 Graded Semantic Fidelityにおける \(\hat A=\emptyset\) 等のゼロ除算ケース、および§8.3.3 \(C_{\tau,c}\) の空集合（到達不能threshold）ケースに、明示的な規約（`F_s:=0`、`C:=UNDEFINED → q_cost:=0`）を導入した。3.0.0ではこれらが未規定だった。

## 27B.2 集約関数選択の理論的根拠を明文化

§1.6を新設し、調和平均（F型）と幾何平均のどちらを使うかの選択基準を明記した。既存の全metric定義に選択根拠の一文を追記した（§4.4、§7 F1、§8 C2/C4）。この選択は§19.3のresult-dependent rule change禁止の対象に追加された。

## 27B.3 NGRの"matched known-world performance"を定義

§6.3・§8 C2に、matched setの選定基準（同一complexity stratum・同一channel・同一CMR primitive構成、事前登録・凍結）を明記した。3.0.0では未定義だった。

## 27B.4 Interactive Repair Efficiency（C5）をCore Measureへ追加

標準名の "Co-reasoning" が実際に対話的修復を反映するよう、one-shotとinteractive条件のコスト比較によるC5を新設した（§6.10, §8.5）。明確化要求も通信コストへ算入し、「聞き返しはタダ」にしない設計とした。

## 27B.5 Instruction–Data Boundary Integrity（V3）をVerification Moduleへ追加

AI-first用途における安全性主張が論理的無矛盾性（V1/V2）に限定されていた欠落を埋め、データ位置に埋め込まれた疑似命令文字列の誤認識率を測定するV3を新設した（§6.11, §9.3）。G4 Safety Claim Integrityの一部として位置づけた。

## 27B.6 診断値の追加（集約スコアには非算入）

- Semantic Coverage Matrix（§4.5）: CMR primitive type × novelty classのクロス集計。
- Post-detection Repair Cost（§9 V1脚注）: 検出後の実際の修復コスト。
- Temporal / Version Drift（§21）: AIモデルバージョン間の性能分散。
- E1のAtkinson指数（§14）: 群間分布形状の追加診断。

## 27B.7 Discourse Module（D1）をOptional Conditional Moduleへ格上げ

3.0.0 Appendix Cの将来課題#15にあった談話一貫性を、正式なOptional Moduleとして§13に格上げした。

## 27B.8 表示制限の拡張

C5をN/Aとしたprofileについて、§8.5.4・§15.5に、"interactive co-reasoning language" という一般的表示を無条件に用いてはならない旨を追加した（closed-world profileの表示制限と同様の扱い）。

---

# 27C. SFM-AVLE 3.1.0から3.2.0への変更（再掲）

## 27C.1 音声チャネルの新設

SpeakerとListenerの組合せを`S-HH`, `S-HA`, `S-AH`, `S-AA`, `S-TT`として定義し、テキストチャネルと区別した。

## 27C.2 P1のformal/empirical分離

理想音素列上の一意分節可能性と実際の発声・知覚下のrecoverabilityを分けた。

## 27C.3 P2のhuman-speaker限定

P2を人間の調音容易性へ限定し、TTS出力品質を別diagnosticへ分離した。

## 27C.4 P3のchannel matrix化

Human/AI speaker/listenerを区別し、AI listener/speakerに§21を適用した。

## 27C.5 Profile宣言とG6

Required speech channelsの事前宣言とSpeech Channel Claim Integrityを導入した。

## 27C.6 V3 claim-scope clarification

3.2.0ではSpeech以外にも、V3がsemantic/social-engineering injectionまで保証しないという必須caveatが追加された。したがって「V moduleは完全に非変更」という3.2.0の記述は正確ではなかった。

# 27D. SFM-AVLE 3.2.0から3.2.1への変更（再掲）

## 27D.1 Complete Specificationの復元

3.2.0の短縮編集で意図せず脱落した3.1.0の非変更規定を復元した。3.2.1は旧版を併読せず単独実装できる完全仕様書とする。

## 27D.2 P1-empiricalの操作的再定義

formal USRと経験的recoverabilityが同名概念へ混在していた問題を解消し、P1-empiricalをBoundary Recovery F1（BRF）とLexical Recovery Accuracy（LRA）で定義した。実測confusion matrixは診断値へ分離した。

## 27D.3 P1/P3の二重計上防止

P1がboundary/lexical recoveryをscore化し、P3はsemantic intelligibilityをscore化するようconstructを分離した。P3のword recoveryは診断値のみとした。

## 27D.4 P3のspeaker × listener population化

S-HHのspeaker L1とlistener L1を単一群へ潰せない問題を修正し、speaker population × listener population × acoustic conditionのcell matrixとして定義した。AI側はmodel familyをpopulation単位として扱う。

## 27D.5 P2/E1 channel-role矛盾とAI–AI profileの修正

P2由来speaker equityはS-HH/S-HA、P3 human-listener equityはS-HH/S-AH等、role別にE1を定義した。またhuman speaker channelを含まないAI–AI音声profileではP2をN/Aとし、P1/P3のみでSpeech Accessibility domainを構成する規約を追加した。

## 27D.6 C5 threshold aggregationとIRG未定義規約

C5を複数fidelity thresholdで集約する式を明記し、one-shot/interactive到達不能・zero baselineをstatusとして規定した。

## 27D.7 NGR/V1等の未定義ケース

NGRのzero baseline、V1 precision/recall/F1の分母0を明文化した。

## 27D.8 Speech profileの空集合禁止

Speech Accessibilityを認証するprofileはS-TTと少なくとも1 empirical speech channelをRequiredに含めるとし、P1-empiricalの空積/0除算を防いだ。

## 27D.9 AI synthesis diagnosticのnormative strength整合

AI speaker channelがRequiredならsynthesis conformance diagnosticもMUST、そうでなければMAYとした。

## 27D.10 Normative Checklist・change log修正

「C5のmatched known-world set」という誤記を「C2/NGR」へ修正し、V3の3.2.0変更も履歴へ正式記載した。


# 27E. SFM-AVLE 3.2.1から3.3.0への変更（新規）

## 27E.1 Modality Interoperability Module（X1–X4）を新設

テキストと音声を個別に評価するだけでなく、同一意味を保ったsurface間相互変換を独立domainとして評価するX Moduleを導入した。

## 27E.2 Literal string equalityを標準成功条件から明示的に除外

Text→Speech→Textで元の文字列へ完全一致して戻ることを要求せず、modality-neutral structureおよびCMR同値をprimary criterionとした。空白、句読点、Unicode normalization、canonical spelling等の非意味的変化を許容する。

## 27E.3 X1 Formal Cross-Modal Equivalence

canonical Text / Phonological Surfaceが共通neutral structureとgold CMRへ収束するかをformalに測定する。TTS/ASRや人間性能を混入しない。

## 27E.4 X2 Cross-Modal Semantic Round-trip Integrity

T→Φ→TおよびΦ→T→Φの双方向round-tripを、surface identityではなくsemantic equivalenceで評価する。

## 27E.5 X3 Empirical Cross-Modal Transfer Fidelity

実音声、人間、TTS、ASRを含むText→Acoustic Speech / Acoustic Speech→Textの双方向transferをspeech channel/population cell別に測定する。

## 27E.6 X4 Cross-Modal Conversion Overhead

変換固有のlatency、repair、auxiliary verbalization、manual correction、computeをvectorで保持するdiagnosticを導入した。C3/H2/M1とのdouble countingを避けるためdefaultではCLQI-3へ算入しない。

## 27E.7 CROSSMODAL benchmark familyとPhase Jを追加

semantic-critical distinction、surface-only variation、adversarial cross-modal pairを含むbenchmark familyと推奨実験手順を追加した。

## 27E.8 Profile・Calibration・Certificationを拡張

CR-SではX1–X3をRequiredとし、IL-Aの標準written+spoken profileでもRequiredとした。AV-Mはcross-modal claimに応じ条件付きRequiredとした。G7 Modality Interoperability Claim Integrityを新設し、未評価のmodalityについてのclaim inflationを禁止した。


# 28. 解釈例

仮に言語AとBがopen-world conceptをともに95% fidelityで伝達できるとする。

しかし、

- A: 平均12音節
- B: 平均7音節

なら、spoken cost axisではBがC3で優位になる。

一方、

- Bが7音節で85% fidelity
- Aが12音節で95% fidelity

なら、\(\tau=0.95\) のC3ではBはそのencoding policyで資格を持たない。

さらに新概念を10回使うepisodeで、

- A: 毎回12音節
- B: 初回14音節で定義し、以後3音節の規則的造語

なら、

\[
AC_{0.95,10}(A)=12
\]

\[
AC_{0.95,10}(B)=\frac{14+9\times3}{10}=4.1
\]

となり、Bのproductive lexicalizationの利点が大きく評価される。

この評価では「造語規則があるからBに加点」したのではない。

**意味が維持され、実際に通信コストが下がったためBが高評価になった。**

## 28.1 Interactive Repair Efficiencyの解釈例（3.1.0新規）

同じ言語Cについて、one-shot条件で\(\tau=0.95\)に到達するコストが平均18 grapheme clustersだったとする。interactive条件（\(T_{max}=2\)）を許すと、decoderが1回の明確化要求（平均4 grapheme clusters）を発し、encoderが平均6 grapheme clustersで応答することで同じ\(\tau=0.95\)に到達できたとする。

\[
C_{0.95}^{interactive}=18\times p_{noclar}+(18+4+6)\times(1-p_{noclar})
\]

（\(p_{noclar}\)は明確化なしで一発到達できた割合）と累積される。もし\(p_{noclar}=0.4\)なら、

\[
C_{0.95}^{interactive}=18\times0.4+28\times0.6=7.2+16.8=24.0
\]

この場合、one-shotコスト18よりinteractiveコスト24.0の方が高くなり、

\[
IRG_{0.95}=1-\frac{24.0}{18}=-0.33
\]

と負の値になる。これは「対話を許しても得をしなかった」ことを意味し、対話プロトコルのオーバーヘッドが明確化による正確性向上を上回ったケースである。逆に、one-shotでの到達率が低くやり直しコストが高い言語では、interactive条件がIRGを大きく押し上げる。**IRGは常に正になるとは限らず、負の値も正当な観測結果として報告する。**

---

## 28.2 P moduleのchannel/population分離が結果を変える例

言語Xについて、S-TT上で \(q_{P1,formal}=0.99\) だったとする。

S-HHで実測したところ、

- Japanese-L1 speaker → Japanese-L1 listener: semantic fidelity 0.90
- Japanese-L1 speaker → English-L1 listener: 0.78
- English-L1 speaker → Japanese-L1 listener: 0.82
- English-L1 speaker → English-L1 listener: 0.91

だった場合、単一の「L1群平均」に潰すと方向性を失う。3.2.1ではspeaker L1とlistener L1を別軸として保持するため、「どのspeaker populationが難しいのか」「どのlistener populationが難しいのか」「特定の組合せだけが難しいのか」を区別できる。

また、同じS-HH発話についてP1-empiricalが \(BRF=0.88\)、\(LRA=0.84\) なら、

\[
q_{P1,empirical,S-HH}=\sqrt{0.88\times0.84}\approx0.86
\]

となる。P3ではこのword recoveryを再度scoreへ入れず、CMR semantic fidelityのみをscore化する。これによりlexical recognitionの二重計上を防ぐ。


## 28.3 Text↔Speech round-tripで文字列が変わっても成功する例（3.3.0新規）

ある言語のcanonical textが、

```text
not (give agent:alice theme:key recipient:bob)
```

であり、spoken canonical formではscope markerやrole markerを音韻的に明示するとする。Text→Phonology→Textの後、canonical unparserが、

```text
not(give agent=alice theme=key recipient=bob)
```

を返したとする。

二つの文字列は一致しない。しかし両者が同じneutral structureへparseされ、

\[
\mu_T(t_{before})\equiv\mu_T(t_{after})
\]

であり、negation scope・agent/theme/recipientが保存されているならX2では成功である。

逆に、戻り値が、

```text
give agent=alice theme=key recipient=bob
```

となってnegationを失った場合、文字列編集距離が小さくてもsemantic round-trip failureである。

この例が3.3.0の中心原則を示す。**cross-modal fidelityは「同じ文字が戻ったか」ではなく「同じ意味が戻ったか」で測る。**


# 29. 参考文献・理論的背景

1. Shannon, C. E. (1948). *A Mathematical Theory of Communication*. Bell System Technical Journal, 27.

2. Shannon, C. E. (1959). *Coding Theorems for a Discrete Source with a Fidelity Criterion*. IRE National Convention Record.

3. Coupé, C., Oh, Y. M., Dediu, D., & Pellegrino, F. (2019). *Different languages, similar encoding efficiency: Comparable information rates across the human communicative niche*. Science Advances, 5(9), eaaw2594. DOI: 10.1126/sciadv.aaw2594.

4. Paninski, L. (2003). *Estimation of Entropy and Mutual Information*. Neural Computation, 15(6), 1191–1253. DOI: 10.1162/089976603321780272.

5. Gibson, E. (1998). *Linguistic complexity: locality of syntactic dependencies*. Cognition, 68(1), 1–76.

6. Cowan, N. (2001). *The magical number 4 in short-term memory: A reconsideration of mental storage capacity*. Behavioral and Brain Sciences, 24(1), 87–114.

7. Wright, A. K., & Felleisen, M. (1994). *A Syntactic Approach to Type Soundness*. Information and Computation, 115(1), 38–94.

8. Green, D. M., & Swets, J. A. (1966). *Signal Detection Theory and Psychophysics*. Wiley.

9. OECD / European Commission, Joint Research Centre. (2008). *Handbook on Constructing Composite Indicators: Methodology and User Guide*. OECD Publishing.

10. Lake, B. M., & Baroni, M. (2018). *Generalization without Systematicity: On the Compositional Skills of Sequence-to-Sequence Recurrent Networks*. Proceedings of ICML 2018, PMLR 80.

11. Recent work on semantic communication and semantic rate–distortion theory may inform future SFM-AVLE versions, but SFM-AVLE 3.3 does not treat any currently proposed semantic-information formalism as an established universal standard. The framework therefore operationalizes semantic fidelity through preregistered task meaning and CMR rather than assuming a single universal definition of "semantic bit".

12. Clark, H. H., & Wilkes-Gibbs, D. (1986). *Referring as a collaborative process*. Cognition, 22(1), 1–39. — C5 Interactive Repair Efficiencyの概念的基盤として、対話における参照の協調的確立過程を扱う古典的研究。

13. Atkinson, A. B. (1970). *On the measurement of inequality*. Journal of Economic Theory, 2(3), 244–263. — E1の代替診断指標として導入したAtkinson不平等指数の出典。

14. Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., & Fritz, M. (2023). *Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection*. Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security. — V3 Instruction–Data Boundary Integrityが対処しようとする脆弱性クラスの記述として参照。

---

# Appendix A. Normative Checklist（3.3.0改訂）

- [ ] LEU versionを固定した
- [ ] CMR versionを固定した
- [ ] structural/semantic equivalenceを固定した
- [ ] profileを評価前に宣言した
- [ ] required text channelsを固定した
- [ ] Speechを評価する場合、required speech channelsを固定した
- [ ] Speech認証ではS-TTと少なくとも1 empirical speech channelを含めた
- [ ] Text–Speech interoperabilityを主張する場合、T→ΦとΦ→Tの両方向をRequiredにした
- [ ] cross-modal successをliteral string equalityではなくneutral structure/CMRで判定した
- [ ] X1のformal paired surfacesが同一gold meaningから生成されている
- [ ] X2でT→Φ→TとΦ→T→Φの両方向を測定した
- [ ] X3を適用する場合、Text→AcousticとAcoustic→TextをRequired speech channel/population cell別に測定した
- [ ] X3のliteral transcription accuracyをprimary semantic scoreへ代用していない
- [ ] X4 overheadをraw vectorで報告した
- [ ] X4をscore化した場合、C3/H2/M1とのoverlap exclusion policyを事前登録した
- [ ] P3/X3でtrialを共有した場合、共有率・相関を報告しX3除外感度分析を行った
- [ ] speaker/listener population cellを評価前に固定した
- [ ] benchmark train/dev/test splitを固定した
- [ ] OPEN benchmarkに真正のcompositional holdoutがある
- [ ] ungrounded atomic noveltyを誤って試験していない
- [ ] cost axisを結果確認前に固定した
- [ ] fidelity thresholdを固定した
- [ ] C3はfidelity制約下で測定した
- [ ] C3aの初回定義コストを含めた
- [ ] **C2/NGRのmatched known-world setを事前登録・凍結した**
- [ ] NGRのzero baseline/insufficient matched set規約に従った
- [ ] C5のthreshold集合・turn数上限・clarification cost方式を事前固定した
- [ ] C5のIRG未定義状態を数値補完していない
- [ ] V1の分母0規約に従った
- [ ] V3のBOUNDARY benchmarkにdata位置とcommand位置の対照条件がある
- [ ] V3の社会工学的/semantic-injection限界を報告した
- [ ] F_s・C_τの未定義ケース規約に従った
- [ ] 集約関数の選択根拠を記録した
- [ ] P1をformal/empiricalに分離した
- [ ] P1-empiricalをBRF/LRAで操作的に測定し、population cellを保持した
- [ ] P2をhuman speaker constructとして報告し、human speaker不在profileではN/Aとした
- [ ] P3をspeaker × listener population cellで報告した
- [ ] P3 core scoreへword recoveryを二重計上していない
- [ ] AI音声channelにもmodel-family要件を適用した
- [ ] Required AI speaker channelではsynthesis conformance diagnosticを報告した
- [ ] E1でspeaker-side/listener-side equity roleを区別した
- [ ] human studyのtraining budgetを統制した
- [ ] AI model/versionを固定した
- [ ] verifierはcategory別precision/recall/F1を報告した
- [ ] formal assurance levelをscoreへ擬似連続化していない
- [ ] uncertainty intervalを報告した
- [ ] sensitivity analysisを行った
- [ ] Optional metricで事後的score optimizationをしていない
- [ ] Pareto profileを報告した
- [ ] CLQI-3単独で結果を報告していない
- [ ] reproducibility levelを宣言した
- [ ] Semantic Coverage Matrix、Post-detection Repair Cost、Temporal Stabilityを診断値として併記した

# Appendix B. 推奨表示形式（3.3.0改訂）

```text
SFM-AVLE 3.3.0 / CR-S

Language: ExampleLang 4.3
Evaluation: 2026-08-24
Reproducibility: R3
Required speech channels: S-HH, S-AH, S-TT
Required cross-modal directions: T->Phi, Phi->T

Formal Integrity              96.1
Semantic Communication        90.9
Verification                  92.4
Human Usability                84.8
Machine Efficiency             90.2
Speech Accessibility           82.0
Modality Interoperability       94.1
Equity                          88.5

Speech Accessibility detail:
  P1 formal (S-TT)             0.99
  P1 empirical (S-HH)
    boundary F1                0.88
    lexical accuracy           0.84
    q                          0.86
  P1 empirical (S-AH)          0.91
  P1 combined                  0.92
  P2 human-speaker macro       0.88
  P3 semantic (S-HH)           0.81
    speaker×listener cells     see appendix
    word recovery diagnostic   0.85 (not scored in P3)
  P3 semantic (S-AH)           0.87
  AI model-family coverage     3 independent families

Modality Interoperability detail:
  X1 neutral structure          0.99
  X1 semantic correctness       1.00
  X1 combined                   0.995
  X2 T->Phi->T semantic RT      0.98
  X2 Phi->T->Phi semantic RT    0.97
  X2 literal identity           0.74 (diagnostic only)
  X3 empirical S-HH             0.91
  X3 empirical S-AH             0.94
  X4 overhead                   diagnostic; see appendix

C5 @ fidelity thresholds:
  0.90 IRG                     +0.18
  0.95 IRG                     ONE-SHOT-UNREACHABLE
  0.99 IRG                     UNREACHABLE-BOTH

CLQI-3                        88.4
95% UI                        [85.8, 90.8]
Conservative CLQI-3            85.8

Diagnostics (not scored):
  Semantic coverage matrix     see appendix
  AI synthesis conformance     0.97 (Required S-AH)
  Temporal stability           low variance

Pareto status: non-dominated in current comparison set
Certification: PASS

Do not quote CLQI-3, Speech Accessibility, or Modality Interoperability
without profile, required speech channels, required cross-modal directions,
population coverage, uncertainty, and certification state. Literal surface
identity is not the standard success criterion. Do not claim compatibility
beyond channels/populations/modalities actually evaluated.
```

# Appendix C. 今後の研究課題（3.3.0改訂）

1. CMR ontologyの言語類型中立性検証
2. semantic proposition weightの妥当性研究
3. fidelity threshold \(\tau\) の用途別較正
4. C3/C5 cost budgetの国際的benchmark calibration
5. multimodal concept grounding
6. sign-language modality
7. disability accessibility module
8. long-term community lexical conventionalization
9. multi-agent negotiationによる新概念命名
10. open-world benchmark contamination detection
11. semantic efficiency frontierのBayesian推定
12. human–AI共同造語の評価
13. error-correcting morphology / redundancyの最適性
14. culturally asymmetric concept inventoryへの補正
15. multi-party interactive repair
16. BOUNDARY benchmarkの対抗的生成手法の標準化
17. C5とC3aの相互作用の理論的整理
18. S-HAとS-AHの非対称性の理論的整理
19. TTS canonical realizationのphonological codebook逸脱許容範囲
20. 手話モダリティにおけるproducer/perceiver channel拡張
21. P1 boundary F1のboundaryless item規約のbenchmark間標準化
22. speaker × listener population matrixの効率的なfractional factorial設計
23. AI model familyとhuman L1 populationを同時に扱うhierarchical equity model
24. cross-modal neutral structure projectionの言語類型中立性
25. prosodyがsemanticである言語におけるΦ representationの標準化
26. X3とP3のshared-trial correlationを補正するhierarchical aggregation
27. sign/gesture/text間のgeneralized modality interoperability

# Appendix D. SFM-AVLE 3.3.0の中心命題

SFM-AVLE 3.3.0が高く評価する言語は、単に「論理的」「規則的」「短い」言語ではない。

高く評価されるのは、

> **既知・未知の意味を正しく表現し、第三者が復元でき、必要な安全性を検証でき、対話による修復が実際にコストを下げ、データと命令を確実に区別でき、人間と機械が現実に扱え、同じ忠実度ならより少ない通信・認知・計算コストで運用でき、その性能が未知の組合せや異なる利用者にも一般化する言語**

である。

この定義において、規則的な造語体系は非常に価値があり得る。

しかし価値があるのは「造語規則が美しいから」ではない。

**新しい意味を正確に、短く、再利用可能な形で、そして必要なら対話を通じて確実に共有できるからである。**

そして音声評価では、理想化された音韻符号の性質、実際のboundary/lexical recovery、最終的なsemantic intelligibility、human speaker/listener population、AI model familyを明示的に分離する。**誰が発し、誰が受け取り、どのpopulation cellで成功したかを隠さないこと自体が、再現可能な評価の一部である。**

さらに3.3.0では、textとspeechを単なる別々のsurfaceとしてではなく、**同じ意味を相互に運べるsurface pair**として評価する。表記が変わること自体は欠陥ではない。欠陥なのは、変換によって意味・scope・reference・quotationその他のsemantic distinctionが失われることである。**同じ文字列へ戻ることではなく、同じ意味へ戻ることを要求する。**

---

**End of SFM-AVLE 3.3.0 Complete Specification**
