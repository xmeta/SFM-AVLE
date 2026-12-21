# 会話の中で概念を定義する

会話の間だけ使う名称を既存の語と規則で定義する。例えば、空でも水用なら「水用のコップ」と呼べる。さらにその定義を使って「水用のコップが入った箱」を定義し、初めの場面にはなかった箱にも適用する。

リポジトリ直下の Python で実行できる。

```python
from research.tavi.definitions import Session
from research.tavi.concept_use import Object

s = Session()
s.interpret("vivi @mi va da pani kopa")
s.interpret("vivi @pa va di @mi peko")
assert s.expand("va @pa") == "va di da pani kopa peko"

water = Object("water")
a = Object("box", contents=(Object("cup", purpose=(water,)),))
b = Object("box", contents=(Object("cup", contents=(water,)),))
assert s.select("va @pa", [a, b]) == (0,)
assert s.request("va pa doli tu mi @pa", [b, a]) == (1,)
```

## 共有する規則

- 送受信者はそれぞれ新しい Session を作り、同じ順で名称と定義文を共有して interpret を呼ぶ。vivi @名前 の後に va で始まる定義を続ける。戻り値は型付きの意味表現。定義には [対象選択機能](CONCEPT_USE.md) が解釈できる閉じた対象記述だけを使う。場面内の位置や選択結果は保存しない。
- 名前は子音と母音 aiueo の組を1〜4回繰り返す。参照には @ を付ける。mi は「私」のままで、@mi だけが新語を表す。引用内では置き換えない。展開後に既存の型検査を行う。
- 新しい定義はすでに展開された語句だけを保存する。未定義の語、自己参照、前方参照、再定義を拒否するため循環は作れない。最大64語。展開前後の1発話は各8192文字、構文の深さは48まで。
- この機能は文字用の追加API。標準パーサーに渡す前に expand を呼ぶ。会話間で同じ名前の意味を引き継がず、辞書の同期は利用側が行う。通信費には名称、定義文、参照記号、辞書の共有や照合も必要になる。

`python -m unittest research.tavi.test_definitions` で動作を確認できる。既知の関係を組み合わせた対象選択の開発例で、未知の原子概念の獲得、人間やAIによる盲検、費用を含む正式評価は未実施。
