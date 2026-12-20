import unittest

from research.tavi import dialogue, dialogue_who as who


class OpenRecipientQuestion(unittest.TestCase):
    def test_same_question_allows_both_named_answers(self):
        self.assertEqual(who.question(), "kena")
        for asker, respondent in (("A", "B"), ("B", "A")):
            for role, utterance in (("guide", "tanafa"), ("recorder", "tanafi")):
                with self.subTest(asker=asker, role=role):
                    self.assertEqual(who.answer(role), utterance)
                    self.assertEqual(who.resolve("kena", utterance, asker=asker,
                                                 respondent=respondent), role)

    def test_closed_question_and_original_profile_keep_their_meanings(self):
        self.assertEqual(dialogue.decode("kenafa"), ("ask", "hand", "guide"))
        self.assertEqual(dialogue.decode("tanafi"), ("report", "hand", "recorder"))
        with self.assertRaises(ValueError):
            dialogue.decode("kena")
        with self.assertRaises(ValueError):
            who.resolve("kenafa", "tanafa", asker="A", respondent="B")

    def test_numeric_shortcut_yes_promise_missing_and_wrong_action_do_not_answer(self):
        for reply in ("1", "tana gi", "tanagi", "sa", "danafa", "tana", "talo"):
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                who.resolve("kena", reply, asker="A", respondent="B")
        for role in (1, "1", "speaker", "unknown", None):
            with self.subTest(role=role), self.assertRaises(ValueError):
                who.answer(role)

    def test_unknown_and_self_answer_are_rejected(self):
        for asker, respondent in (("A", "A"), ("C", "B"), ("A", None)):
            with self.subTest(asker=asker, respondent=respondent), self.assertRaises(ValueError):
                who.resolve("kena", "tanafa", asker=asker, respondent=respondent)


if __name__ == "__main__":
    unittest.main()
