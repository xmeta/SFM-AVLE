import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_batch as b


class BatchTest(unittest.TestCase):
    def test_stop_and_no_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root/"src"
            src.write_bytes(b"abc")
            pin = hashlib.sha256(b"abc").hexdigest()
            with patch.object(b, "available_kib", return_value=b.MIN_AVAILABLE_KIB), \
                 patch.object(b.digest, "advance", side_effect=OSError) as call:
                result = b.run_batch(src, root/"checkpoints", root/"events", sha256=pin,
                                     size=3, expected_chain="", unit_bytes=1, units=3)
                self.assertEqual(result["status"], "BLOCKED")
                call.assert_called_once()
            rows = [json.loads(x) for x in (root/"events").read_bytes().splitlines()]
            self.assertEqual([r["event"] for r in rows], ["CONTRACT","INTENT","FAILURE","END"])
            with self.assertRaises(ValueError):
                b.run_batch(src, root/"checkpoints", root/"events", sha256=pin, size=3, expected_chain="")

    def test_resource_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root/"src"
            src.write_bytes(b"abc")
            with patch.object(b, "available_kib", return_value=0), patch.object(b.digest, "advance") as call:
                result = b.run_batch(src, root/"checkpoints", root/"events", sha256="0"*64,
                                     size=3, expected_chain="")
            self.assertEqual(result["confirmed_new_bytes"], 0)
            self.assertIn("BLOCKED", result["status"])
            call.assert_not_called()

    def test_full_and_already_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root/"src"
            src.write_bytes(b"abc")
            pin = hashlib.sha256(b"abc").hexdigest()
            value = dict(source={"size":3}, start=0, end=3, chain="1"*64,
                         chunk_sha256=pin, final_sha256=pin)
            with patch.object(b, "available_kib", return_value=b.MIN_AVAILABLE_KIB), \
                 patch.object(b.digest, "advance", return_value=value):
                a = b.run_batch(src, root/"checkpoints", root/"events", sha256=pin, size=3, expected_chain="")
                c = b.run_batch(src, root/"checkpoints", root/"events2", sha256=pin, size=3, expected_chain="1"*64)
            self.assertEqual(a["confirmed_new_bytes"], 3)
            self.assertEqual(c["confirmed_new_bytes"], 0)
            self.assertEqual(a["status"], "FULL-PIN-MATCH")
            self.assertFalse(a["startup_authorized"])


if __name__ == "__main__":
    unittest.main()
