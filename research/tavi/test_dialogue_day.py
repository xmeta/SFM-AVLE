from datetime import date, datetime, timezone
import unittest

from research.tavi import dialogue, dialogue_day as day


class OpenMeetingDay(unittest.TestCase):
    def test_today_and_tomorrow_are_distinct_answers(self):
        self.assertEqual(day.question(), "keha")
        timestamp = datetime.fromisoformat("2026-04-30T23:30:00-04:00")
        for meaning, utterance, expected in (
            ("today", "tahape", date(2026, 4, 30)),
            ("tomorrow", "tahapi", date(2026, 5, 1)),
        ):
            with self.subTest(meaning=meaning):
                self.assertEqual(day.answer(meaning), utterance)
                self.assertEqual(day.resolve("keha", utterance, spoken_at=timestamp), expected)

    def test_response_date_not_utc_date_or_previous_turn(self):
        before = datetime.fromisoformat("2026-12-31T23:59:00-04:00")
        after = datetime.fromisoformat("2027-01-01T00:01:00-04:00")
        other_offset = before.astimezone(timezone.utc)
        self.assertEqual(day.resolve("keha", "tahape", spoken_at=before), date(2026, 12, 31))
        self.assertEqual(day.resolve("keha", "tahape", spoken_at=after), date(2027, 1, 1))
        self.assertEqual(day.resolve("keha", "tahape", spoken_at=other_offset), date(2027, 1, 1))
        self.assertEqual(day.resolve("keha", "tahapi", spoken_at=before), date(2027, 1, 1))

    def test_leap_day_and_calendar_limit(self):
        ts = datetime.fromisoformat("2028-02-28T12:00:00+05:30")
        self.assertEqual(day.resolve("keha", "tahapi", spoken_at=ts), date(2028, 2, 29))
        with self.assertRaises(ValueError):
            day.resolve("keha", "tahapi", spoken_at=datetime.max.replace(tzinfo=timezone.utc))

    def test_missing_frame_or_unknown_reply_are_not_guessed(self):
        good = datetime.fromisoformat("2027-01-01T00:00:00+00:00")
        for bad in (None, good.date(), good.replace(tzinfo=None), "+00:00"):
            with self.subTest(frame=bad), self.assertRaises(ValueError):
                day.resolve("keha", "tahape", spoken_at=bad)
        for reply in ("sa", "taha", "tahapu", "tahapi\n", "tahapepi", "porabege"):
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                day.resolve("keha", reply, spoken_at=good)
        for meaning in (0, "yesterday", "unknown"):
            with self.subTest(meaning=meaning), self.assertRaises(ValueError):
                day.answer(meaning)

    def test_original_today_clock_time_and_new_day_do_not_mix(self):
        self.assertEqual(dialogue.decode("porabege"), ("propose", "meet_today", 15))
        self.assertEqual(dialogue.commitments([("A", "porabege"), ("B", "sa")]),
                         {"A": ("meet_today", 15), "B": ("meet_today", 15)})
        with self.assertRaises(ValueError):
            dialogue.decode(day.question())
        with self.assertRaises(ValueError):
            day.resolve("porabege", "tahape",
                        spoken_at=datetime.fromisoformat("2027-01-01T00:00:00+00:00"))


if __name__ == "__main__":
    unittest.main()
