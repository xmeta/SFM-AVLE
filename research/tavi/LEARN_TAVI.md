# はじめての Tavi Unified 0.2

[型付き意味表現・日常の10例](SEMANTIC.md) も参照。
まず水を頼んでみよう。話し手は mi、聞き手は tu。doli は「誰が・誰に・何を」の順に三つの語句を取る。pa を先頭の va のすぐ後に置けば依頼になる。

|入力|読み方・意図|
|---|---|
| `va ha` | こんにちは |
| `va pa doli tu mi pani` | 私に水を渡してください |
| `va pu doli mi tu pani` | あなたに水を渡すと約束します |
| `va hi` | ありがとう |
| `va hani` | もう一度お願いします |
| `va ho` | ちょっと待ってください |
| `va hu` | ごめんなさい |

話者が交代すると mi と tu の指す人も入れ替わる。相手の言葉をそのまま繰り返すと授受の向きが変わる。

## 読み上げる

練習用の規則として、母音 a i u e o は /a i u e o/、子音は同じIPA記号で読み、例外は y /j/ と r /ɾ/。va は /va/。各語の先頭音節を少し強く、母音を省かず、語の間を軽く区切り、発話の終わりで一拍休む。疑問は ke で示す。抑揚に頼らない。例の依頼は va | pa | do-li | tu | mi | pa-ni と練習する。縦線とハイフンは入力しない。引用を含む場合は[検査付きの綴り](SPOKEN.md)を使える。自然な音声対話での引用規則は未検証。

## 尋ねる・訂正する

ke の後の知りたい箇所に疑問語を入れる。疑問語がなければ真偽を問う。

|入力|意味|
|---|---|
| `va ke fu go tu lu` | どこへ行きますか |
| `va ta fu go mi seki` | 私は駅に行きます |
| `va te fu go mi mise` | 訂正します。店に行きます |
| `va ke ba baki ma buka` | 誰が本を買いましたか |
| `va ke ba baki tu mo` | 何を買いましたか |
| `va ke ni le kuru tu` | いつ来ますか |
| `va ke go tu seki` | 駅に行きますか |
| `va paku go mi seki` | 駅に行ってもいいですか |

li は「なぜ」、lafi は「どうやって」、lupi は「いくつ」。理由→結果、経路→移動、数→物の順で使う。

|入力|意味|
|---|---|
| `va ke so li go tu seki` | なぜ駅へ行くのですか |
| `va ke mita lafi go tu seki` | どんな経路で駅に行きますか |
| `va ke baki tu kasu lupi buka` | 本を何冊買いますか |

## 文を組み合わせる

|入力|意味|
|---|---|
| `va so rani no go mi soko` | 雨なのでそこへ行かない |
| `va lo rani matu mi` | 雨なら私は待つ |
| `va la rani go mi soko` | 雨だがそこへ行く |
| `va ta momo mi fu kuru sa` | 彼が来ると私は思う |
| `va ta yomu mi ri buka ni nani baki mi re` | 私は昨日買った本を読む |
| `va ta moti mi ku pani kopa` | 私は水用のコップを持っている |
| `va ni tima xu "bege" xu "bibegu" kuru mi` | 15時30分に来る |
| `va ni data xu "bibebebubuga" xu "gu" xu "bibegi" kuru mi` | 2024年2月29日に来る |

ri の直後に修飾される名詞、次に説明の節を置く。その節の re が名詞と同じものを指す。ku は修飾語と主要語を組にする。用途は `va da pani kopa`（水用のコップ）、今の中身は `va di pani kopa`（水の入ったコップ）と区別できる。[造語と追加説明の例](CONCEPT_USE.md)も参照。日付はグレゴリオ暦の年・月・日、時刻は24時間制の時・分。タイムゾーンは別途共有する。

## 固有名詞と既存の表現を埋め込む

|入力|意味|
|---|---|
| `va ta go za "田中 太郎" za "東京"` | 田中太郎は東京へ行く |
| `va ta sira mi zi "LLM"` | 私は借用語 LLM の指すものを知っている |
| `va ta muko mi xa "kapakakapa"` | 私が作用域付きの報告条件を確認する |
| `va me ta moti mi kasu xu "gu" buka ta seta ki xo "ka"` | 私は本を2冊持ち、これは赤いという条件を満たす |
| `va zu "pani"` | 旧Dailyの「付き添ってください」。統合版の水とは区別する |

入力は一行につき va と一つの式。語の境界は半角空白一つ。語ごとに[語彙表](EVERYDAY.md)の個数だけ式を続ける。深さは根を0として48まで、全体8192文字まで。引用はJSON文字列一つで、復号後2048文字以内、空白だけの内容やUnicodeのC分類は使えない。引用内容を統合版の命令として再解釈しない。

|標識|形式|動作例|
|---|---|---|
|xu|Number の構文（加算）| `va xu "lagigu"` |
|xi|Binding| `va xi "mofekitapimikamamirakarafa"` |
|xe|Chain、フレーム間は空白一つ| `va xe "kina mofekitapimikamamirakarafa mofekitikamamirakarafa"` |
|ze|Echo Refer| `va ze "kapakasatama"` |

既存の各形式は標識の内側でそのまま解析される。外側の語順・項数と内側の構文を検査する。全体の型検査、日常の指示対象の自動解決、発話の真偽判定、訂正の自動反映、自然な応答の生成は行わない。旧Dailyの限定的な応答規則は[別の実験](DIALOGUE.md)である。

[外側の関係節を指す ru と対話処理](IR_CONTEXT.md) ・ [会話内の新しい語の定義](DEFINITIONS.md)

## 自分で試す

リポジトリ直下で次を実行し、上の例を一行ずつ貼り付ける。正準表記と意味の木が表示される。

```sh
python -m research.tavi.unified
```

練習問題は「あなたは昨日何を買いましたか」。答えの一例は `va ke ni nani baki tu mo`。質問と依頼、私とあなた、過去と未来を一つずつ入れ替え、復元結果を比べる。

## 話者が交代する場合の確認

[文脈を指定する追加機能](unified_context.py)では、発話ごとに話者と聞き手を指定できる。以下をリポジトリ直下の Python で実行する。

```python
from research.tavi.unified_context import Frame, replay

a = Frame("A", "B")
b = Frame("B", "A")
print(replay([
    (a, "va pa doli tu mi pani"),                # 水を渡してください
    (b, "va ho"),                               # ちょっと待って
    (a, 'va te doli tu mi kasu xu "gu" buka'),  # 訂正します。本を2冊です
    (b, 'va pu doli mi tu kasu xu "gu" buka'),  # あなたに本を2冊渡します
]))
```

結果は `('promised', Transfer(giver='B', recipient='A', item='book', count=2))`。この約束は受け渡しの実行を意味しない。最後の動詞句の先頭を `tori tu mi`（あなたが私から受け取る）に替えても同じ関係になる。訂正後に水を渡すと答えた場合は不一致として ValueError になる。

対象は一つの依頼に対する二人の会話。依頼者の te は依頼全体を置き換える。返答側の ho は保留、haku は拒否。約束または拒否で終了する。he だけでは確定しない。扱える品物は buka、pena、kasi、teli、kaba、peko、kopa、pani、pano、riso、tana、kafi、pomo、sola。数量は省略または正の整数リテラルで、省略を1とはみなさない。

一般の式では `ground(a, "va ni natu kuru mi", local_day=date(2024, 2, 28))` のように発話時点の現地日付を渡せる（`from datetime import date`）。この例は A が2月29日に来るという意味になる。日付を渡さなければ昨日・明日は相対表現のまま残す。mi と tu の解決は統合版の式に限り、引用内の名前や旧形式の中は変更しない。CLI は構文確認専用で、この追加機能は Python API から使う。

## 複数人で依頼を並行する

A が B に「C に水を渡して」と頼み、同時にもう一件、本を頼む。水だけを取り消しても、本の依頼は残る。次は[グループ用の追加機能](group_requests.py)で動く例。

```python
from research.tavi.group_requests import say, replay

book = replay("ABC", [
    ("A", "B", say(1, 0, 'va pa doli tu za "C" pani')),
    ("A", "B", say(2, 0, "va pa doli tu mi buka")),
    ("A", "B", say(1, 0, "va te haku")),
    ("B", "A", say(2, 0, "va pu doli mi tu buka")),
])
print(book[1].status, book[2].status)  # cancelled promised
```

参加者は同じ会話内で一意な英大文字 A〜Z。発話ごとに話者と聞き手を指定する。渡し手は依頼を受けた人に限り、受取人には参加者の名前も使える。確認できない三人称を推測しない。依頼ごとに owner（依頼者）、revision（版）、terms（依頼内容）、status（状態）を保持。terms は取り消した後も履歴として残る。約束の成立は promised のみ。

say は本文の前に vo、正の依頼番号、0から始まる版番号、番号二つの[検査音節](PROTECTED.md)を置く。例えば依頼1の初版の保留は `vo gi ga qo va ho`。短い番号なら一発話につき4音節増える。番号は Number の256ビット以内の整数。通常の統合版CLIには接頭部を渡さず、上記の API で扱う。

依頼者の te による訂正は現在の版を指定し、受理後に版が1増える。保留は版を進めない。依頼者の te haku は取消、返答者の haku は拒否。終了後は番号を再利用しない。会話内で同じ番号を二重に割り当てず、同じ履歴順と参加者情報を共有する前提。古い版への返答や宛先違いなどがあると replay は全体を ValueError で拒否する。検査音節は番号部分の単一音節置換を検出する。本文、話者の真正性、別の有効な番号を選び間違えた場合は保証しない。

## 人間試験への引き継ぎ

この教材と同じ例文は練習用に限る。確認試験では未知の組合せを別に用意し、学習時間、事前知識、辞書条件を固定する。文字で意味を選ぶ課題と音声だけで行動を選ぶ課題を別に実施し、初回の正解、聞き返し後の正解、時間、授受や否定の反転、遅延後の再生を記録する。参加同意と撤回手順を整え、匿名の試行IDで欠測と失敗を分ける。現時点で可読性、聞き取りやすさ、習得時間、DAILY得点は未測定。

