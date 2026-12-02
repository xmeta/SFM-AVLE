"""Independent hand-computed controls for finite primitive introduction."""
import copy
from hashlib import sha256
import json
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
        for non_object in ([], "not a dict", 123, None):
            with self.assertRaises(ValueError):
                novel_fault_audit.verify_parent(non_object)
        for missing_key in (
            "protocol", "contract_sha256", "certification_effect",
            "lojban", "learning", "audio", "sessions", "invalid_controls",
            "reuse_query_perturbations", "prefix_cost_totals",
        ):
            missing = copy.deepcopy(valid)
            del missing[missing_key]
            with self.assertRaises(ValueError):
                novel_fault_audit.verify_parent(missing)
        for field, bad_value in (
            ("protocol", "OTHER/0.1.0"),
            ("contract_sha256", "0" * 64),
            ("certification_effect", "CERTIFIED"),
            ("lojban", "PASS"),
            ("learning", "MEASURED"),
            ("audio", "MEASURED"),
            ("sessions", "256"),
            ("matched_per_candidate", 8191),
            ("definition_messages_full_sessions", 511),
            ("invalid_controls", []),
        ):
            tampered = copy.deepcopy(valid)
            tampered[field] = bad_value
            with self.assertRaises(ValueError):
                novel_fault_audit.verify_parent(tampered)
        tampered_ctrl_val = copy.deepcopy(valid)
        tampered_ctrl_val["invalid_controls"]["bad bit"] = "ACCEPTED"
        with self.assertRaises(ValueError):
            novel_fault_audit.verify_parent(tampered_ctrl_val)
        tampered_ctrl_missing = copy.deepcopy(valid)
        del tampered_ctrl_missing["invalid_controls"]["bad bit"]
        with self.assertRaises(ValueError):
            novel_fault_audit.verify_parent(tampered_ctrl_missing)
        tampered_mut = copy.deepcopy(valid)
        tampered_mut["reuse_query_perturbations"]["rejected"] -= 1
        with self.assertRaises(ValueError):
            novel_fault_audit.verify_parent(tampered_mut)
        tampered_cost = copy.deepcopy(valid)
        tampered_cost["prefix_cost_totals"]["32"]["reuse"]["ascii_bytes"] += 1
        with self.assertRaises(ValueError):
            novel_fault_audit.verify_parent(tampered_cost)

    def test_fault_audit_binds_raw_parent_bytes_digest(self):
        valid = novel_audit.run()
        compact = json.dumps(valid, sort_keys=True, separators=(",", ":")).encode("utf-8")
        pretty = json.dumps(valid, sort_keys=True, indent=2).encode("utf-8")
        self.assertNotEqual(compact, pretty)
        out_compact = novel_fault_audit.run(compact)
        out_pretty = novel_fault_audit.run(pretty)
        self.assertEqual(out_compact["parent_report_sha256"], sha256(compact).hexdigest())
        self.assertEqual(out_pretty["parent_report_sha256"], sha256(pretty).hexdigest())
        self.assertNotEqual(out_compact["parent_report_sha256"], out_pretty["parent_report_sha256"])
        # Same semantic fault results regardless of parent JSON whitespace.
        out_compact_no_digest = {k: v for k, v in out_compact.items() if k != "parent_report_sha256"}
        out_pretty_no_digest = {k: v for k, v in out_pretty.items() if k != "parent_report_sha256"}
        self.assertEqual(out_compact_no_digest, out_pretty_no_digest)
        # Reject non-bytes inputs, invalid JSON bytes, and injected digest arguments.
        for bad_input in (valid, compact.decode("utf-8"), b"{invalid json", b"[]"):
            with self.assertRaises(ValueError):
                novel_fault_audit.run(bad_input)
        with self.assertRaises(TypeError):
            novel_fault_audit.run(compact, "0" * 64)


if __name__ == "__main__":
    unittest.main()
