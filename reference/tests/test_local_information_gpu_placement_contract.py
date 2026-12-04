import copy
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_placement_contract as c


def fixture():
    model = {"bytes": c.layout.MODEL_BYTES, "sha256": c.r.MODEL_PIN}
    expected = {"libggml-cuda.so": {"bytes": 222477048, "sha256": "a"*64},
                "liba.so": {"bytes": 12, "sha256": "b"*64},
                "liba.so.1": {"bytes": 12, "sha256": "b"*64}}
    def prefix(pin, n):
        return {"source_bytes": pin["bytes"], "source_sha256": pin["sha256"],
                "prefix_bytes": n, "remaining_source_bytes": pin["bytes"]-n,
                "unconfirmed_target_bytes": 0, "historical_reread_verified": True,
                "current_stat_continuity_verified": True, "current_payload_reread_performed": False,
                "whole_file_sha256": None, "independent_full_file_verified": False}
    prior = {"status": "BLOCKED", "layout_inventory_sha256": "c"*64,
             "partial_flat": {"verified_names": ["liba.so"], "verified_count": 1,
                "verified_bytes": 12, "remaining_runtime_bytes": 222477060,
                "report_sha256": "d"*64, "current_stat_continuity_verified": True,
                "historical_whole_file_target_sha256_verified": True,
                "full_flat_isolation_verified": False, "physical_block_independence_verified": False,
                "current_payload_rehashed": False},
             "prefixes": {"backend": prefix(expected["libggml-cuda.so"], c.prefix.MAX_PREFIX),
                          "model": prefix(model, 5*c.UNIT)}}
    return {"schema": "E1-FINAL-LAYOUT/1", "expected": expected}, prior


class PlacementContractTest(unittest.TestCase):
    def test_fresh_budget_no_prefix_or_alias_credit(self):
        inv, prior = fixture()
        with patch.object(c.layout, "historical_inventory_matches", return_value=True):
            result = c.plan(inv, prior)
        total = 222477072+c.layout.MODEL_BYTES
        self.assertEqual(result["fresh_layout_payload_bytes"], total)
        self.assertEqual(result["future_total_logical_bytes"], 6*total)
        self.assertEqual(result["fresh_layout_confirmed_bytes"], 0)
        self.assertEqual(result["existing_backend_remaining_authorized_bytes"], 0)
        self.assertEqual(result["alias_groups"][0]["deduplication_credit_bytes"], 0)
        self.assertFalse(result["transfer_authorized"])

    def test_corrupt_or_cap_mismatch(self):
        for key,value in (("prefix_bytes", c.prefix.MAX_PREFIX+1), ("whole_file_sha256", "a"*64),
                          ("unconfirmed_target_bytes", 1)):
            inv, prior = fixture()
            prior["prefixes"]["backend"][key] = value
            with patch.object(c.layout, "historical_inventory_matches", return_value=True):
                with self.assertRaises(ValueError):
                    c.plan(inv, prior)
        inv, prior = fixture()
        prior["partial_flat"]["verified_names"] = ["liba.so", "liba.so"]
        with patch.object(c.layout, "historical_inventory_matches", return_value=True):
            with self.assertRaises(ValueError):
                c.plan(inv, prior)

    def test_synthetic_interruption_and_exact_commit(self):
        file = c.file_plan("liba.so", {"bytes": c.UNIT+7, "sha256": "a"*64}, 0, False)
        intent = {"kind": "intent", "offset": 0, "length": c.UNIT, "previous": c.r.digest(c.r.encoded(file))}
        commit = {"kind": "commit", "intent_sha256": c.r.digest(c.r.encoded(intent)), "end": c.UNIT,
                  "source_sha256": "b"*64, "target_sha256": "b"*64, "io_bytes": 4*c.UNIT}
        args = {"payload_limit": 2*c.UNIT, "logical_io_limit": 8*c.UNIT, "seconds": 1}
        cut = c.dry_run_journal(file, [intent], **args)
        self.assertEqual(cut["unconfirmed_intent_bytes"], c.UNIT)
        self.assertTrue(cut["terminal_stop"])
        self.assertEqual(cut["confirmed_prefix_bytes"], 0)
        following = {"kind": "intent", "offset": c.UNIT, "length": 7, "previous": c.r.digest(c.r.encoded(commit))}
        result = c.dry_run_journal(file, [intent,commit,following], **args)
        self.assertEqual(result["confirmed_prefix_bytes"], c.UNIT)
        self.assertEqual(result["unconfirmed_intent_bytes"], 7)
        self.assertFalse(result["whole_file_sha256_verified"])
        self.assertEqual(result["real_target_confirmed_bytes"], 0)
        bad = copy.deepcopy(commit); bad["target_sha256"] = "c"*64
        with self.assertRaises(ValueError):
            c.dry_run_journal(file, [intent,bad], **args)
        with self.assertRaises(ValueError):
            c.dry_run_journal(file, [intent], **{**args,"payload_limit":1})
        with self.assertRaises(ValueError):
            c.dry_run_journal(file, [], **{**args,"seconds":21})
