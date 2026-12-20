# Tavi Daily の追加試作：会議は何日？

[日常対話](DIALOGUE.md) の既存例は、今日の開始時刻についてαで15時、βで16時に合意する。ここでは別の任意プロファイルで、共同で特定済みの会議について「何日？」と聞き、答えの日付を復元する。時刻の提案や同意は成立させない。両プロファイルは混ぜない。

| 発話 | 意味 |
| --- | --- |
| `keha` | 会議は何日ですか？ |
| `tahape` | 今日です。 |
| `tahapi` | 明日です。 |

`ha` は日付を問う対象、この試作では共有の会議だけ。`pe` と `pi` はそれぞれ今日と明日。**返答を行った時点の現地日付**を用いる。質問した日の情報や実行機の時刻は使わない。

例：回答者が 2026年4月30日23:30（UTC−04:00）に `tahapi` と答えたら、会議日は5月1日。UTCに換算するとその時点ですでに5月1日だが、会議日を5月2日にずらしてはいけない。午前0時をまたいでから答えた場合は、その新しい発話日の方を使う。

```python
from datetime import datetime
from research.tavi.dialogue_day import resolve

day = resolve("keha", "tahapi",
              spoken_at=datetime.fromisoformat("2026-04-30T23:30:00-04:00"))
assert day.isoformat() == "2026-05-01"
```

リポジトリ直下で `python -m unittest research.tavi.test_dialogue research.tavi.test_dialogue_day`。日付と明示されたUTCオフセットがなければ拒否する。固定オフセット付き日時を与える小さな試作なので、時刻帯名からの変換、夏時間の推定、他の日付表現、複数会議、自由会話、音声・人間評価および公式得点は扱わない。
