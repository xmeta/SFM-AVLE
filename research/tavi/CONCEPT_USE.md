# 用途と中身を区別する造語

「水用のコップ」と「水の入ったコップ」はどちらも ku pani kopa と言えるが、水用のコップが空なら後者には当てはまらない。関係を指定して伝えるときは次の形を使う。

|短い形|同じ意味の関係節|意味|
|---|---|---|
| `va da pani kopa` | `va ri kopa reka re pani` | 水用のコップ |
| `va di pani kopa` | `va ri kopa noka re pani` | 今、水が入っているコップ |
| `va di da pani kopa peko` | `va ri peko noka re ri kopa reka re pani` | 水用のコップが入っている箱 |

da と di はそれぞれ「用途として想定した中身」と「実際の中身」を先に置き、次に容器を置く。reka と noka は述語なので容器が先。短い形を解析すると長い形と同じ型付きの木になる。短縮で生じる関係節が外側の re を取り込まないように、修飾側に未束縛の re がある短縮形は拒否する。従来の ku は関係を指定しないので、自動選択には使わない。通常形の旧プロファイルで da は平叙を示す。ここでは必ず va から始める。

## 依頼を絞り込む

```python
from research.tavi.concept_use import Object, resolve_request

water, tea = Object("water"), Object("tea")
scene = [
    Object("cup", purpose=(water,), contents=(tea,)),
    Object("cup", purpose=(water,), contents=(water,)),
    Object("cup", purpose=(tea,), contents=(water,)),
]
request = "va pa doli tu mi da pani kopa"
assert resolve_request(request, scene) == (0, 1)
assert resolve_request(request, scene, clarification="va di pani kopa") == (1,)
```

依頼は「水用のコップをください」。二つ残るので「水の入ったコップ」と追加で指定すると、二番目だけが残る。追加説明は元の条件との積集合を取る。候補がなければ空のタプルを返す。対象の選択までを扱い、聞き返しの自動生成や物の受け渡しは行わない。

## 公開開発試験

リポジトリ直下で `python -m research.tavi.concept_panel` と `python -m unittest research.tavi.test_concept_use` を実行する。

共有するのは cup・box・bag・water・coffee・rice・tea の7種類と2関係。用途・内容の記録は完全と仮定し、空欄は「該当なし」を意味する。未知の種類は拒否する。単一の条件に合う子が一つ以上あれば成立する。内側に別の条件を入れることもできる。

各段で3種の容器と2関係を選び、末端に4種類の中身を置く。全経路を一つずつ物体として並べ、短い形と関係節で同じ経路を特定できるか、後者は陳列を逆順にして検査する。受け手には発話と物体の記録のみを渡し、正解の位置や複合語の辞書を渡さない。

|段数|一致数|短い形の総音節|関係節の総音節|
|---|---:|---:|---:|
|1|24 / 24|144|216|
|2|144 / 144|1,296|2,160|

発話ごとに va を含み、空白・休止・検査音節・再送・共有語彙の学習費は含めない。公開した有限規則の機械試験であり、未知の原子概念の獲得、人間やAIの理解、非公開課題への汎化、SFM-AVLEの正式な語彙生成診断は未評価。
