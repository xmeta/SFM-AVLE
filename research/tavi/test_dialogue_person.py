import unittest

from research.tavi import dialogue, dialogue_person as person


class PersonalHandover(unittest.TestCase):
    def test_same_transfer_across_turns(self):
        a, b = person.Frame("A", "B"), person.Frame("B", "A")
        pairs = [
            (a, "panamo", person.Handover("request", "B", "A")),
            (b, "daname", person.Handover("promise", "B", "A")),
            (b, "panamo", person.Handover("request", "A", "B")),
            (a, "daname", person.Handover("promise", "A", "B")),
        ]
        for frame, spoken, expected in pairs:
            with self.subTest(frame=frame, spoken=spoken):
                self.assertEqual(person.decode(frame, spoken), expected)
                self.assertEqual(person.encode(frame, expected.act, expected.recipient), spoken)

    def test_repetition_does_not_guess_a_turn_change(self):
        frame = person.Frame("A", "B")
        for spoken in ("panamo", "panamo"):
            self.assertEqual(person.decode(frame, spoken).recipient, "A")

    def test_missing_frame_and_impossible_giver_recipient_are_rejected(self):
        for args in (("A", "A"), ("A", "C"), (None, "B")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                person.Frame(*args)
        with self.assertRaises(ValueError):
            person.decode(None, "panamo")
        frame = person.Frame("A", "B")
        for spoken in ("paname", "danamo", "panama", "panafa", "panamo\n", "panamomo"):
            with self.subTest(spoken=spoken), self.assertRaises(ValueError):
                person.decode(frame, spoken)
        for act, recipient in (("request", "B"), ("promise", "A"), ("confirm", "B"), ("request", "C")):
            with self.subTest(act=act, recipient=recipient), self.assertRaises(ValueError):
                person.encode(frame, act, recipient)

    def test_original_dialogue_is_unchanged_and_profiles_do_not_mix(self):
        self.assertEqual(dialogue.decode("panafa"), ("request", "hand", "guide"))
        with self.assertRaises(ValueError):
            dialogue.decode("panamo")


if __name__ == "__main__":
    unittest.main()
