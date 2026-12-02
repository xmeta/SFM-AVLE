"""Independent hand-computed controls for finite primitive introduction."""
import copy
import unittest

from research.tavi import novel, novel_audit, novel_fault_audit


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


    def test_fault_audit_rejects_tampered_parent_report(self):
        valid = novel_audit.run()
        novel_fault_audit.verify_parent(valid)
        for field, bad_value in (
            ("protocol", "OTHER/0.1.0"),
            ("contract_sha256", "0" * 64),
            ("certification_effect", "CERTIFIED"),
            ("matched_per_candidate", 8191),
            ("definition_messages_full_sessions", 511),
        ):
            tampered = copy.deepcopy(valid)
            tampered[field] = bad_value
            with self.assertRaises(ValueError):
                novel_fault_audit.verify_parent(tampered)
        tampered_mut = copy.deepcopy(valid)
        tampered_mut["reuse_query_perturbations"]["rejected"] -= 1
        with self.assertRaises(ValueError):
            novel_fault_audit.verify_parent(tampered_mut)
        tampered_cost = copy.deepcopy(valid)
        tampered_cost["prefix_cost_totals"]["32"]["reuse"]["ascii_bytes"] += 1
        with self.assertRaises(ValueError):
            novel_fault_audit.verify_parent(tampered_cost)


if __name__ == "__main__":
    unittest.main()
