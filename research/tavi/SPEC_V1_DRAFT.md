# Tavi / Echo 統合言語仕様ドラフト（v1.0.0-draft・非規範）

本仕様は、SFM-AVLE の固定有限課題で検証済みの二層プロファイル構成（Core / Readable 層と Compact / Wire 層）を、第三者が独立実装・評価可能な形に整理した**非規範ドラフト**である。

## 1. 共有音韻・字句層（16 音節 CV アルファベット）

すべての正準符号は、以下の 16 個の 2 文字 CV 音節（ASCII 2 バイト／音節）からなる。

```text
idx:  0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
syl: ka  ki  ta  ti  pa  pi  ma  mi  na  ni  sa  si  ra  ri  fa  fi
```

* 連続符号の境界は 2 文字固定。奇数長または未登録音節を含む列は即時拒否する。
* 意味・文法上の曖昧性を避けるため、前置記法と固定引数個数を用いる。

## 2. Core / Readable プロファイル（人間・LLM・検証器向け）

### 2.1 単一対象の性質記述・質問（`Tavi 0.1` 互換）

```ebnf
utterance  = ("da" | "ke"), SP, referent, SP, expression ;
referent   = "du", ("ku" | "tu", {"ku" | "tu"}) ;
expression = word | "no", SP, expression
           | ("me" | "vo"), SP, expression, SP, expression ;
word       = literal, {literal} ;
literal    = ("k" | "t" | "p" | "m" | "n" | "s" | "r" | "f"), ("a" | "i") ;
```

* 子音は 8 性質、母音 `a` は肯定、`i` は否定を表す。`word` 内では性質順位を厳密に増加させる。
* `da` は平叙、`ke` は真偽疑問、`no` / `me` / `vo` は順に否定・連言・選言。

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

* `bind_s` の指示対象が世界内で 0 件なら `absent`、2 件以上なら `ambiguous` として原子的に拒否する。
* 既定義名の再定義（`redefinition`）、未定義名の参照（`undefined`）も原子的に拒否する。

## 3. Compact / Wire プロファイル（`Echo Refer 0.2 Compact`）

`Echo Refer 0.1` の未使用文頭音節 7 個を**直近の `active` 束縛個体に対する述語束（1 音節）**として割り当てる。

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

* `active` は `bind_s` または単項述語 `pred1_s` で最後に指定された個体に更新される。
* `bundle_s` が `active == None` で現れた場合は `undefined` として拒否する。
* `Echo Refer 0.1` の既存フレームは変更なしでそのまま復号・評価可能（後方互換）。

### 3.1 列末検査符号（GF(16)）

`body` に対し左から `h ← mul2(h) ^ idx(syl)`（初期値 `0`）を計算し、末尾に `ALPHABET[mul2(h)]` を付与する。受信側は `body + check_syl` 全体の剰余が `0` でないフレームを拒否する。

## 4. 検証済みベンチマーク結果（固定有限条件）

実装：`research/tavi/echo_refer_compact.py`、回帰試験：`reference/tests/test_echo_refer_compact.py`。

| 条件 | Echo Refer 0.1 | Echo Refer 0.2 Compact | 削減率 |
|---|---:|---:|---:|
| 32 概念 × `(bind, p, s, r)`（32 フレーム） | 352 音節（11.00/frame） | 160 音節（5.00/frame） | **−54.5%** |
| 32 概念 × 全 7 非空部分集合（224 フレーム） | 1,792 音節（8.00/frame） | 1,120 音節（5.00/frame） | **−37.5%** |
| 単一音節置換の検出（224 フレーム全数） | 100.00% | **16,800 / 16,800（100.00%）** | — |
| 隣接音節交換の検出（224 フレーム全数） | 100.00% | **874 / 874（100.00%）** | — |

## 5. 適合・拒否契約と既知の限界

* **保証範囲**：境界既知のフレームに対する無損失復元、束縛エラーの原子的拒否、単一音節置換および異なる隣接音節交換の 100% 検出。
* **範囲外（未保証）**：挿入・削除・多重誤り・任意距離交換の検出、自動訂正、暗号学的真正性。
* **未測定**：人間での学習・可読性（`#10`, `#31`）、実音声（`#14`）、複数 LLM による盲検読解・量化順序識別（`#34`, `#45`, `#65`, `#96`）。
