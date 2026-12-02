"""Independent hand-computed controls for finite primitive introduction."""
import unittest

from research.tavi import novel, novel_audit


class NovelPrimitiveTest(unittest.TestCase):
    def test_identity_and_extension_are_distinct(self):
        r = novel.Receiver()
        r.define("do ze va vi va vi")
        r.define("do zu va vi va vi")
        a = r.query("da duku ze pa")
        b = r.query("da duku zu pa")
        self.assertEqual(a.extension, b.extension)
        self.assertEqual(a.truth, b.truth)
        self.assertNotEqual(a, b)
        self.assertEqual(a, novel.inline("da duku ze pa va vi va vi"))

    def test_receiver_has_no_initial_grounding(self):
        a, b = novel.Receiver(), novel.Receiver()
        a.define("do ze va vi vi vi")
        b.define("do ze vi va va va")
        self.assertTrue(a.query("da duku ze pa").truth)
        self.assertFalse(b.query("da duku ze pa").truth)
        with self.assertRaises(ValueError):
            novel.Receiver().query("da duku ze pa")

    def test_rejected_definition_is_atomic(self):
        r = novel.Receiver()
        r.define("do ze va vi va vi")
        before = r.snapshot()
        for message in ("do zu va vi va za", "do ze vi va vi va"):
            with self.assertRaises(ValueError):
                r.define(message)
            self.assertEqual(r.snapshot(), before)
        with self.assertRaises(ValueError):
            r.query("ke duku zu pi")

    def test_cost_counts_setup_and_framing(self):
        d = "do ze va vi va vi"
        q = "da duku ze pa"
        inline = q + " va vi va vi"
        self.assertEqual(novel_audit.measure([d,q]), {
            "messages":2,"syllables":11,"ascii_bytes":30,"framing_bytes":2})
        self.assertEqual(novel_audit.measure([inline]), {
            "messages":1,"syllables":9,"ascii_bytes":25,"framing_bytes":1})
        self.assertEqual(novel_audit.measure([d,q,q]), {
            "messages":3,"syllables":16,"ascii_bytes":43,"framing_bytes":3})
        self.assertEqual(novel_audit.measure([inline,inline]), {
            "messages":2,"syllables":18,"ascii_bytes":50,"framing_bytes":2})


if __name__ == "__main__":
    unittest.main()
