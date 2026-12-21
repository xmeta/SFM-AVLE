import unittest

from research.tavi import spoken
from research.tavi.channel_resilience import (
    SYNC_MARKER,
    audit_spoken_frame,
    cost_breakdown,
    decode_stream_resync,
    encode_stream,
)


class ChannelResilienceTests(unittest.TestCase):
    def test_cost_breakdown_separates_plain_and_spoken(self):
        costs = cost_breakdown("sess1", "A", "B", "va pe gona tu")
        self.assertGreater(costs["plain_body_syllables"], 0)
        self.assertEqual(costs["plain_check_syllables"], 1)
        self.assertEqual(
            costs["plain_total_syllables"],
            costs["plain_body_syllables"] + costs["plain_check_syllables"],
        )
        self.assertEqual(costs["spoken_check_syllables"], 2)
        self.assertEqual(
            costs["spoken_total_syllables"],
            costs["spoken_header_syllables"]
            + costs["spoken_body_syllables"]
            + costs["spoken_check_syllables"],
        )
        self.assertGreater(costs["spoken_overhead_vs_plain"], 0)

    def test_spoken_single_fault_insert_and_dual_check_stratified(self):
        stats = audit_spoken_frame("sess1", "A", "B", "va ta no hosi mi ka")
        for key in ("single_sub", "adj_transpose", "single_delete", "single_insert"):
            with self.subTest(fault=key):
                self.assertGreater(stats[key].tested, 0)
                self.assertEqual(stats[key].misaccepted, 0)
                self.assertEqual(stats[key].rejected, stats[key].tested)
        # Verify single_insert is truly exhaustive across all n + 1 positions.
        n = len(spoken.spell("sess1", "A", "B", "va ta no hosi mi ka")) // 2
        self.assertEqual(stats["single_insert"].tested, (n + 1) * 16)

        # Dual-checksum-preserving perturbations genuinely pass BOTH checksum equations.
        for key in (
            "two_sub_dual_check_session",
            "two_sub_dual_check_routing",
            "two_sub_dual_check_header",
            "two_sub_dual_check_body",
            "two_sub_dual_check_header_body",
            "two_sub_dual_check_payload_check",
        ):
            with self.subTest(fault=key):
                st = stats[key]
                self.assertEqual(st.checksum_passed, st.tested)
                self.assertEqual(st.rejected + st.misaccepted, st.tested)
        # Verify concrete known misacceptances are captured for routing and negation body.
        self.assertEqual(stats["two_sub_dual_check_routing"].misaccepted, 3)
        self.assertEqual(stats["two_sub_dual_check_body"].misaccepted, 3)
        self.assertEqual(stats["two_sub_dual_check_session"].misaccepted, 0)
        self.assertEqual(stats["two_sub_dual_check_header_body"].misaccepted, 13)
        self.assertEqual(stats["two_sub_dual_check_payload_check"].misaccepted, 7)

    def test_resync_after_deletion_and_insertion(self):
        f1 = spoken.spell("s1", "A", "B", "va pe gona tu")
        f2 = spoken.spell("s1", "B", "A", "va pino gona tu")
        f3 = spoken.spell("s1", "A", "B", "va ta no hosi mi ka")

        bad_f1 = "ka" + f1
        bad_f2 = f2[:-2]
        stream = encode_stream((bad_f1, bad_f2, f3))
        self.assertIn(SYNC_MARKER, stream)

        decoded = decode_stream_resync(stream, session="s1")
        self.assertIsNone(decoded[0])
        self.assertIsNone(decoded[1])
        self.assertEqual(decoded[2], ("A", "B", "va ta no hosi mi ka"))

    def test_wrong_session_fails_independently(self):
        f1 = spoken.spell("s1", "A", "B", "va pe gona tu")
        f2 = spoken.spell("s2", "A", "B", "va pino gona tu")
        decoded = decode_stream_resync(encode_stream((f1, f2)), session="s1")
        self.assertEqual(decoded[0], ("A", "B", "va pe gona tu"))
        self.assertIsNone(decoded[1])


if __name__ == "__main__":
    unittest.main()
