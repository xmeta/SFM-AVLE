from pathlib import Path
import re
import unittest

from research.tavi.unified import LEXICON, WORDS, TAGS, parse, render


class Unified(unittest.TestCase):
    def test_guide(self):
        source = Path(__file__).with_name("LEARN_TAVI.md").read_text(encoding="utf8")
        examples = re.findall(r"`(va [^`\n]+)`", source)
        self.assertGreaterEqual(len(examples), 30)
        for example in examples:
            self.assertEqual(render(parse(example)), example)
        self.assertEqual(parse("va pa doli tu mi pani").meaning(),
                         ("request", ("give", ("you",), ("i",), ("water",))))
        self.assertEqual(parse('va xu "lagigu"').meaning(), ("number", ("+", 1, 2)))
        self.assertEqual(parse('va za "va no mi"').meaning(), ("name", "va no mi"))
        self.assertEqual(parse('va zu "pani"').meaning(), ("daily", ("request", "stay")))

    def test_lexicon(self):
        self.assertEqual(len(WORDS), 193)
        self.assertEqual(len({v[0] for v in WORDS.values()}), len(WORDS))
        table = Path(__file__).with_name("EVERYDAY.md").read_text(encoding="utf8")
        for word, (name, n, gloss) in LEXICON.items():
            self.assertRegex(word, r"^(?:[bcdfghjklmnpqrstwy][aiueo]){1,2}$")
            self.assertIn(f"|{word}|{name}|{n}|{gloss}|", table)
        for word, (_, n) in WORDS.items():
            if word in ("data", "tima", "ri", "re", "ru"):
                continue
            sample = "va " + word + " mi"*n
            self.assertEqual(render(parse(sample)), sample)

    def test_invalid(self):
        for text in ["va", "va  mi", "va mi mi", "va re", "va ri buka mi",
                     "va ri buka me re ru re", "va ri pana mafu mi da re kaba", "va pa doli tu mi", "va za mi",
                     'va zi " "', 'va za "X" mi', 'va za "\\u000a"',
                     'va tima xu "bibuga" xu "ga"', 'va data xu "bibebebubugi" xu "gu" xu "bibegi"',
                     'va xu "bagu"', 'va xu "lagi"', 'va xu "lagigu" mi',
                     "va " + "ta "*49 + "mi", "va " + "ta "*4100 + "mi",
                     *(f'va {tag} "!"' for tag in TAGS if tag not in ("za", "zi"))]:
            with self.subTest(text=text[:50]), self.assertRaises(ValueError):
                parse(text)

    def test_generalized_relative_gaps(self):
        # Multiple local gaps (#244 counterexample), self-relation, and nested inner+outer refs.
        samples = [
            "va ri pana me mafu mi re sira tu re",
            "va ri pana miru re re",
            "va ri pana me mafu mi re sira mu ri kaba me miru re tu miru ru re re",
        ]
        for text in samples:
            with self.subTest(text=text):
                self.assertEqual(render(parse(text)), text)
