# Tavi / Echo 統合言語仕様ドラフト（v1.0.0-draft・非規範）

この文書の旧形式と、[Unified 0.2 の型付き意味表現](SEMANTIC.md)・[境界込みの連続符号](STREAM_COST.md) は適用範囲が異なる。Compact 単体は語境界を外部から与える。

本仕様は、SFM-AVLE の固定有限課題で検証済みの二層プロファイル構成（Core / Readable 層と Compact / Wire 層）を、第三者が独立実装・適合検証可能な形に整理した**非規範の技術仕様ドラフト**である。人間・実音声・複数 LLM における実証評価（第 5 節の未測定項目）は含まないため、現時点の位置づけは正式規格や本会議論文ではなく、再現可能な言語設計の技術ノートである。

## 1. 共有音韻・字句層（16 音節 CV アルファベット）

すべての正準符号は、以下の 16 個の 2 文字 CV 音節（ASCII 2 バイト／音節）からなる。

```text
idx:  0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
syl: ka  ki  ta  ti  pa  pi  ma  mi  na  ni  sa  si  ra  ri  fa  fi
```

* 連続符号の境界は 2 文字固定であり、フレーム境界自体は外部で既知とする。奇数長または未登録音節を含む列は即時拒否する。
* 意味・文法上の曖昧性を避けるため、前置記法と固定引数個数を用いる。

## 2. Core / Readable プロファイル（人間・LLM・検証器向け）

**重要**：以下の 2.1（`Tavi 0.1`）と 2.2（`Echo Refer 0.1`）は、共有 CV アルファベットを土台としつつ、**互いに独立した語彙・世界モデル**を持つ別レジスタである。2.1 の 8 性質（`PHYSICAL-8`）と 2.2 の関係述語 `P` / `S` / `R` を同一語彙として混同してはならない。

### 2.1 単一対象の性質記述・質問（`Tavi 0.1` 互換）

```ebnf
utterance  = ("da" | "ke"), SP, referent, SP, expression ;
referent   = "du", ("ku" | "tu", {"ku" | "tu"}) ;
expression = word | "no", SP, expression
           | ("me" | "vo"), SP, expression, SP, expression ;
word       = literal, {literal} ;
literal    = ("k" | "t" | "p" | "m" | "n" | "s" | "r" | "f"), ("a" | "i") ;
```

`word` 内では以下の性質順位（`0..7`）を厳密に増加させる。母音 `a` は肯定（`+1`）、`i` は否定（`-1`）を表す（正本実装：`research/tavi/language.py`、`PHYSICAL-8`）。

| 順位 | 子音 | 性質（英語） | 性質（日本語） | 肯定 | 否定 |
|---:|---|---|---|---|---|
| 0 | `k` | `red` | 赤い | `ka` | `ki` |
| 1 | `t` | `round` | 丸い | `ta` | `ti` |
| 2 | `p` | `large` | 大きい | `pa` | `pi` |
| 3 | `m` | `heavy` | 重い | `ma` | `mi` |
| 4 | `n` | `hard` | 硬い | `na` | `ni` |
| 5 | `s` | `smooth` | 滑らかである | `sa` | `si` |
| 6 | `r` | `moving` | 動いている | `ra` | `ri` |
| 7 | `f` | `luminous` | 発光している | `fa` | `fi` |

**真理条件**（世界 $w$ は各参照対象 `ref` に 8 つの真偽値 $w(\mathrm{ref}) \in \{\top, \bot\}^8$ を割り当てる全確定関数）：

* **リテラル** $(c_j, \mathrm{pol})$: $\mathrm{pol}=+1$ のとき $w(\mathrm{ref})_j = \top$、$\mathrm{pol}=-1$ のとき $w(\mathrm{ref})_j = \bot$ で真。
* **語** `word`: 列内のすべてのリテラルの連言（1 語 = 同一対象が同時に満たすべき条件の集合）。
* **論理演算**: `no e` は $\neg\llbracket e\rrbracket$、`me e1 e2` は $\llbracket e_1\rrbracket \land \llbracket e_2\rrbracket$、`vo e1 e2` は $\llbracket e_1\rrbracket \lor \llbracket e_2\rrbracket$。
* **発話行為**: `da`（平叙）と `ke`（真偽疑問）は同じ命題の真理値を評価し、それぞれ `("assert", v)` / `("ask", v)` を返す。未登録の `referent` や観測値欠落は推測せず拒否する。

### 2.2 複数文・個体参照フレーム（`Echo Refer 0.1` 互換）

```ebnf
frame    = {sentence}, check_syl ;
sentence = bind_s | pred1_s | pred2_s ;
bind_s   = ("ka" | "ki"), expr ;        (* ta / ti へ一意個体を束縛 *)
pred1_s  = ("pa" | "sa"), name ;        (* P(x) / S(x) *)
pred2_s  = "ra", name, name ;           (* R(x, y) *)
name     = "ta" | "ti" ;
expr     = concept | ("ra" | "ri"), expr, expr ;
```

対象領域は固定 ID `{0, 1}` を持つ二個体領域とし、各文に対応する世界（単項述語 `P`, `S` と二項述語 `R` の完全 Boolean 表、計 256 世界）を評価時に与える（契約：`research/tavi/defined_concept_contract.json`）。`P`, `S`, `R` は 2.1 の `PHYSICAL-8` とは別の抽象述語である。

* **`bind_s`**: 指示式 `expr` を満たす個体が世界内でちょうど 1 件のとき、その個体を `ta`（`ka`）または `ti`（`ki`）へ束縛する。0 件なら `absent`、2 件以上なら `ambiguous` としてフレーム全体を原子的に拒否する。
* **`pred1_s` / `pred2_s`**: 束縛済み名 `name` が指す個体に対し、それぞれ $P(x)$ / $S(x)$ / $R(x, y)$ の真偽を評価する。
* **束縛エラー**: 既定義名の再定義（`redefinition`）および未定義名の参照（`undefined`）も原子的に拒否する。

## 3. Compact / Wire プロファイル（`Echo Refer 0.2 Compact`）

`Echo Refer 0.1` の未使用文頭音節 7 個を、**直近の `active` 束縛個体に対する述語束（1 音節）**として割り当てる。

```ebnf
compact_sentence = bind_s | pred1_s | pred2_s | bundle_s ;
bundle_s         = "ma" | "mi" | "na" | "ni" | "fa" | "fi" | "ta" ;
```

| 音節 | mask | 展開される文列（`active` 個体 `x`） |
|---|---:|---|
| `ma` | 1 | `p(x)` |
| `mi` | 2 | `s(x)` |
| `na` | 3 | `p(x), s(x)` |
| `ni` | 4 | `r(x, x)` |
| `fa` | 5 | `p(x), r(x, x)` |
| `fi` | 6 | `s(x), r(x, x)` |
| `ta` | 7 | `p(x), s(x), r(x, x)` |

* **`active` 状態の更新規則**: `active` は `bind_s` または単項述語 `pred1_s`（`pa` / `sa`）で最後に指定された個体に更新される。二項述語 `pred2_s`（`ra`）および `bundle_s` 自体は `active` を更新しない。
* `bundle_s` が `active == None` で現れた場合は `undefined` として拒否する。
* `Echo Refer 0.1` の既存フレームは変更なしでそのまま復号・評価可能（後方互換）。

### 3.1 列末検査符号（GF(16)）の厳密定義と理論的限界

体 $\mathrm{GF}(16) = \mathrm{GF}(2)[X] / (X^4 + X + 1)$ 上で、$X$ 倍演算 `mul2` を次のように定義する（正本：`research/tavi/scope_code.py`）。

```python
def mul2(x: int) -> int:
    # 0 <= x < 16
    return ((x << 1) & 15) ^ (3 if x & 8 else 0)
```

送信側は `body` の各音節インデックスに対し左から `h ← mul2(h) ^ idx(syl)`（初期値 `0`）を計算し、末尾に検査音節 `c = ALPHABET[mul2(h)]` を付与する。受信側が `body + check_syl` 全体に対して同じ更新を実行すると、最終値は

$$h' = \mathrm{mul2}(h) \oplus \mathrm{idx}(c) = \mathrm{mul2}(h) \oplus \mathrm{mul2}(h) = 0$$

となる。受信側は $h' \neq 0$ または `len(text) < 4`・奇数長・未登録音節を含むフレームを拒否する。

* **代数的保証範囲**: 終端から距離 $d$ の単一音節置換（差 $e \neq 0$）は $e X^d \neq 0$ を、異なる隣接音節の交換（$a \neq b$）は $(a \oplus b)(X \oplus 1) X^d \neq 0$ を生じるため、任意の有効符号語について検出される。
* **理論的限界**: 検査符号は 4 bit（16 状態）の剰余しか持たないため、ランダムな多重誤りの見逃し確率は原理的に約 $1/16$（6.25%）である。挿入・削除および任意距離の交換の検出は保証しない。

## 4. 検証済みベンチマーク結果と状態依存コスト

実装：`research/tavi/echo_refer_compact.py`、回帰試験：`reference/tests/test_echo_refer_compact.py`。

| 条件 | Echo Refer 0.1 | Echo Refer 0.2 Compact | 削減率 |
|---|---:|---:|---:|
| 32 概念 × `(bind, p, s, r)`（32 フレーム） | 352 音節（11.00/frame） | 160 音節（5.00/frame） | **−54.5%** |
| 32 概念 × 全 7 非空部分集合（224 フレーム） | 1,792 音節（8.00/frame） | 1,120 音節（5.00/frame） | **−37.5%** |
| 単一音節置換の検出（**224 フレーム標本全数**） | 100.00% | **16,800 / 16,800（100.00%）** | — |
| 隣接音節交換の検出（**224 フレーム標本全数**） | 100.00% | **874 / 874（100.00%）** | — |

**圧縮率の解釈に関する注意（`active` 状態依存のコスト）**：

* `Echo Refer 0.1` は各文で参照対象 `(ta / ti)` を明示するのに対し、`0.2 Compact` の削減分には (1) 複数述語の 1 音節化に加えて、(2) **直近 `active` 個体への暗黙参照による省略**が含まれる。
* これは純粋な情報量削減ではなく**復号器の状態依存性の導入**である。述語文（`pa` / `sa`）が連続すると暗黙に参照先が移動するため、フレーム外での文の脱落や並べ替えに対する誤参照リスクが増える。したがって、上表の削減率は「フレーム境界と文順序が完全に保たれる条件での通信長トレードオフ」として解釈すべきである。
* 表内の `100.00%`（`16,800/16,800`, `874/874`）は**当該 224 フレーム標本集合に対する全数検査結果**である。単一置換・隣接交換の一般的な検出保証は第 3.1 節の代数的性質に由来し、標本集合外の多重誤りや挿入・削除には及ばない。

### 4.1 量化順序・方向の最小識別と欠測耐性（`#194`）

`0.3.0` の非識別問題（`w07/w01/w08/w05`）を解消するため、従来の言語比較の再現には `research/tavi/scope_oracle.py`（[SCOPE_ORACLE.md](SCOPE_ORACLE.md)）で全数検証された以下の 5 世界（関係 `0b0000`, `0b1001`, `0b0110`, `0b0011`, `0b0101`）を基準とする。

* 単純識別の最小は 2 世界（`0b1001`, `0b0011`）。従来の 5 世界は空関係アンカーを必須とし、任意の 1 世界の欠測に耐える条件で最小となる。
* 全 256 世界で $\forall x \exists y\ R(x, y)$ と $\exists y \forall x\ R(x, y)$ を分離できるのは 32 世界（恒等 `0b1001`・反対角 `0b0110`）のみ。
* 方向（`xy` vs `yx`）分離用の `0b0011`・`0b0101` と全偽アンカー `0b0000` を加えることで、4 式の全 6 ペアを完全に識別する。

## 5. 適合・拒否契約と既知の限界

* **代数的・仕様上の保証範囲**：境界既知のフレームに対する無損失復元、束縛エラー（`absent` / `ambiguous` / `redefinition` / `undefined`）の原子的拒否、および単一音節置換・異なる隣接音節交換の検出（第 3.1 節）。
* **範囲外（未保証）**：挿入・削除・多重誤り（4 bit 剰余による確率的見逃しあり）・任意距離交換の検出、自動訂正、暗号学的真正性。
* **未測定**：人間での学習・可読性（`#10`, `#31`）、実音声（`#14`）、複数 LLM による盲検読解・量化順序識別（`#34`, `#45`, `#65`, `#96`）。

## 6. 適合テストスイートと固定契約

独立実装の適合確認には、以下の固定契約 JSON と標準テストスイートを使用する。

* **固定契約**：
  * `research/tavi/contract.json`（`Tavi 0.1` 基本契約）
  * `research/tavi/defined_concept_contract.json`（二個体領域・`P`/`S`/`R` 抽象述語契約）
  * `research/tavi/scope_code_contract.json`（`GF(16)` 符号契約）
  * `research/tavi/scope_contract.json`（型付き作用域契約）
* **回帰・適合テスト実行コマンド**：

```sh
PYTHONPATH=reference:. python -B -m unittest \
  reference.tests.test_echo_refer \
  reference.tests.test_echo_refer_compact \
  reference.tests.test_echo_confirmation \
  reference.tests.test_scope_oracle -v
```

## 7. 関連する独立研究プロファイル（`#205`〜`#219`）

以下は本ドラフト（`Tavi 0.1` / `Echo Refer`）とは独立した、**非規範の言語プロファイルと、その設計・評価資料**である。いずれも既存仕様・固定契約・公式得点には自動統合しない。

* **語根・概念選定**: [Tier 0 基本語根 16 語](roots/README.md)（`#205`）、[概念選定実験 01（LOGICAL-8 / WordNet）](concepts/README.md)（`#206`）
* **作用域・文脈・連鎖参照**: [Scope 0.1](concepts/SCOPE.md)（`#207`）、[Scope Join 0.1](concepts/JOIN.md)（`#211`）、[Scope Context 0.1](concepts/CONTEXT.md)（`#213`）、[Binding 0.1](concepts/BINDING.md)（`#214`）、[Chain 0.1](concepts/CHAIN.md)（`#215`）
* **数値・算術・共通課題・ロジバン比較**: [Tavi Number 0.1](NUMBERS.md)（`#217`）、[共通課題 0.1](COMMON_PANEL.md)（`#218`）、[`NUMBER-DEV-1` 比較結果](../lojban_tavi/NUMBER_RESULTS.md)（`#219`）

## 付録 A. オプションアダプター：確認質問・保留・決選・確定前撤回（`echo_confirmation.py`）

曖昧な導入に対して同期的に確認質問を行う場合は、`research/tavi/echo_confirmation.py`（`#193`）のアダプターを適用できる。既定の動作・旧形式・評価規格・認証には影響しないため、コア仕様からは分離して記載する。

* 最初の 2 票が一致すれば即確定する。不一致の場合、`hold` は保留（拒否）、`repair` は 3 票目を採用する。
* 無回答・不正形式・撤回は確定せず、撤回は当該導入の確定前に限る。質問の繰り返しは検査付き `ka`、撤回は検査付き `ki` を用いる。
* **合成条件での設計検証**（5,888 意図 × 3 方式 × 5 反転条件）：無誤りは全方式成功、`repair` は 1 回目のみ／2 回目のみ誤答の各 5,888 件で正解、`hold` は全件保留（1・2 回目同時誤答は全方式誤り）。確認通信費は単回 **36,480 CV**、2 回 **60,032 CV**、3 回 **83,584 CV**。実運用の話者独立性および成功率は未推定であり、この数値は設計上の可能性の確認にとどまる。
