"""Small independent regression controls for protected declarations."""
import unittest

from research.tavi import novel_parity as parity


class ParityTest(unittest.TestCase):
    def test_rejected_parity_does_not_commit(self):
        r = parity.Receiver()
        self.assertEqual(r.define("do zu vi vi vi vi vi"),"ya")
        before = r.snapshot()
        self.assertEqual(r.define("do ze va vi vi vi vi"),"yi")
        self.assertEqual(r.snapshot(),before)
        with self.assertRaises(ValueError):
            r.query("da duku ze pa")
        self.assertEqual(r.snapshot(),before)
        self.assertEqual(r.define("do ze va vi vi vi va"),"ya")
        self.assertTrue(r.query("da duku ze pa").truth)

    def test_even_fault_is_not_detected(self):
        r = parity.Receiver()
        self.assertEqual(r.define("do ze va va vi vi vi"),"ya")
        self.assertTrue(r.query("da duku ze pa").truth)
        self.assertTrue(r.query("da dutu ze pa").truth)

    def test_retry_and_abort(self):
        good = "do ze va vi vi vi va"
        bad = "do ze vi vi vi vi va"
        r = parity.Receiver()
        frames,ok = parity.transmit(r,bad,good)
        self.assertEqual(frames,[bad,"yi",good,"ya"])
        self.assertTrue(ok)
        r = parity.Receiver()
        frames,ok = parity.transmit(r,bad,bad)
        self.assertEqual(frames,[bad,"yi",bad,"yi"])
        self.assertFalse(ok)
        self.assertEqual(r.snapshot(),{})

    def test_malformed_and_redefinition(self):
        r = parity.Receiver()
        for msg in ("do ze va vi vi vi", "do ze va vi vi vi za",
                    "do ze va  vi vi vi va", "do xx va vi vi vi va"):
            self.assertEqual(r.define(msg),"yi")
            self.assertEqual(r.snapshot(),{})
        self.assertEqual(r.define("do ze va vi vi vi va"),"ya")
        before = r.snapshot()
        self.assertEqual(r.define("do ze vi vi vi vi vi"),"yi")
        self.assertEqual(r.snapshot(),before)

    def test_transmit_rejects_invalid_feedback(self):
        class _BadFeedbackReceiver:
            def define(self, _message):
                return "yo"

        with self.assertRaisesRegex(ValueError, "invalid feedback"):
            parity.transmit(_BadFeedbackReceiver(), "do ze va vi vi vi va", "do ze va vi vi vi va")


if __name__ == "__main__":
    unittest.main()
