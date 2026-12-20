import unittest
from itertools import permutations

from research.tavi.group_requests import Transfer, replay, say
from research.tavi.protected import TALK


def turn(pair, key, body, rev=0):
    return (*pair, say(key, rev, "va " + body))


class GroupRequests(unittest.TestCase):
    def test_all_interleavings(self):
        # Two identical requests and one with a different owner and named recipient.
        events = [
            turn("AB", 1, "pa doli tu mi pani"), turn("BA", 1, "pu tori tu mi pani"),
            turn("AB", 2, "pa doli tu mi pani"), turn("AB", 2, "te haku"),
            turn("CA", 3, 'pa doli tu za "B" buka'), turn("AC", 3, 'pu doli mi za "B" buka'),
        ]
        runs = 0
        for order in permutations(range(6)):
            if any(order.index(i) > order.index(i+1) for i in (0, 2, 4)):
                continue
            book = replay("ABC", (events[i] for i in order))
            self.assertEqual([book[k].status for k in (1, 2, 3)],
                             ["promised", "cancelled", "promised"])
            self.assertEqual(book[1].terms, Transfer("B", "A", "water", None))
            self.assertEqual(book[3].terms, Transfer("A", "B", "book", None))
            runs += 1
        self.assertEqual(runs, 90)

    def test_stale_and_wrong_party(self):
        initial = turn("AB", 1, 'pa doli tu za "C" pani')
        hold = turn("BA", 1, "ho")
        old = turn("BA", 1, 'pu doli mi za "C" pani')
        change = turn("AB", 1, 'te doli tu mi kasu xu "gu" buka')
        reset = turn("AB", 1, 'te doli tu za "C" pani', 1)
        latest = turn("BA", 1, 'pu doli mi za "C" pani', 2)
        history = [initial, hold, change, reset]
        self.assertEqual(replay("ABC", history)[1].revision, 2)
        self.assertEqual(replay("ABC", history+[latest])[1].status, "promised")
        self.assertEqual(replay("ABC", [initial, hold])[1].status, "held")
        self.assertEqual(replay("ABC", [initial, turn("BA", 1, "haku")])[1].status, "refused")
        for events in [history+[old], history+[hold], history+[latest, latest],
                       [initial, turn("BC", 1, "haku")], [initial, turn("CB", 1, "te haku")],
                       [initial, turn("BA", 1, "pu doli mi tu pani")],
                       [initial, turn("BA", 1, 'pu doli mi za "C" buka')],
                       [initial, turn("AB", 1, "te haku"), initial],
                       [initial, change, turn("BA", 1, "pu doli mi tu buka", 1)],
                       [initial, initial], [initial, turn("BA", 2, "ho")],
                       [turn("AB", 1, 'pa doli tu za "D" pani')],
                       [turn("AB", 1, 'pa doli tu za "B" pani')],
                       [turn("AB", 1, "pa doli tu sa pani")], [latest]]:
            with self.assertRaises(ValueError):
                replay("ABC", events)

    def test_header(self):
        text = say(25, 0, "va pa doli tu mi pani")
        self.assertEqual(replay("AB", [("A", "B", text)])[25].status, "pending")
        parts = text.split(" ", 4)
        for k in (1, 2, 3):
            for i in range(0, len(parts[k]), 2):
                for cv in TALK:
                    if cv == parts[k][i:i+2]:
                        continue
                    bad = parts.copy()
                    bad[k] = parts[k][:i]+cv+parts[k][i+2:]
                    with self.assertRaises(ValueError):
                        replay("AB", [("A", "B", " ".join(bad))])
        for key in (0, True, -1, 2**256):
            with self.assertRaises(ValueError):
                say(key, 0, "va ho")
