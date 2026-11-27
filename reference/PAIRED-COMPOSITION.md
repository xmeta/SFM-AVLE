# PAIR-COMP/1.0.0：二命題の対応付き公開開発コーパス

#45 の初回実モデル試行では PAIR-REL/1.0.0 の英語・人工言語が48/48に達した。構造的複雑性を一段増やす新規研究素材として PAIR-COMP を導入する。実モデルで難しくなるかは未測定であり、天井効果の解消を保証しない。

3参加者の順序付き第一ペア6通り × 第二節での共有参加者役割2通り（chain: a→b, b→c / converge: a→b, c→b）× 独立した二命題の肯否4通り × 可能性を持つ節の割当2通り = 96意味、各言語96表現、合計288。第一述語see、第二述語help固定。全三参加者を使用する。可能性は必ず片方の命題にのみ付く。二節は独立の命題であり、論理結合子、条件、量化、照応や談話推論の試験ではない。

| arm | 同一意味の例 |
|---|---|
| ja | アキがベニを見ない可能性がある。 ベニがチカを助ける。 |
| en | It is possible that Aki does not see Beni. Beni helps Chika. |
| mini | a vek b - ? \| b lum c + ! |

CMRはp1/p2を明示し、各命題のnegatedを真偽値で必須、片方のみmodality:possible、critical_featuresは重複なしの和集合。既存の厳密canonical比較を維持する。独立した正解監査ではなく、同一著者の既存限定文法parserを利用した逆変換・有限全数検査。語彙・説明言語・学習・tokenizer差は未統制。公開開発KNOWN素材であり、正式C1/C3、CVL、認証を付与しない。

## 生成・照合

```sh
PYTHONPATH=reference python -m sfm_avle_ref.paired_composition generate --directory pair-comp
PYTHONPATH=reference python -m sfm_avle_ref.paired_composition verify --directory pair-comp
```

生成元と依存PAIR-RELソースのdigest、入力ファイルhashをmanifestに記録する。独立実験の事前登録ではない。旧PAIR-RELのgolden manifest、採点や既存実験は変更しない。CIで全数対応・一意性、意味変異、原本照合、既存local decoder prepare互換性を検査する。

ローカルの[paired study](PAIRED-STUDY.md) は `--corpus-id PAIR-COMP/1.0.0` で本コーパスを選択できる。OpenRouterの対応経路は [OPENROUTER-COMPOSITION.md](OPENROUTER-COMPOSITION.md) を参照。いずれも新規事前登録・固定コーパスdigest・288件の予算/停止契約・対応集計を使用し、既存実験結果は変更しない。高難度化、モデル差、順序効果は #34 等の後続研究として扱う。
