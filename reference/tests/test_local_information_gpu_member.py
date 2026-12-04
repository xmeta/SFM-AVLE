import ctypes.util
import hashlib
import io
from pathlib import Path
import platform
import tarfile
import tempfile
import unittest
from research.lojban_tavi import local_information_gpu_digest as d
from research.lojban_tavi import local_information_gpu_member as m


class MemberTest(unittest.TestCase):
    def test_cap(self):
        r = m.LimitedReader(io.BytesIO(b"abc"), 2)
        self.assertEqual(r.read(2), b"ab")
        with self.assertRaises(m.BudgetStop):
            r.read(1)
        self.assertEqual(r.count, 2)

    @unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64"
                         and ctypes.util.find_library("crypto") == "libcrypto.so.3", "Linux digest ABI")
    def test_completed_pin_and_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "fixture.tar.gz"
            data = b"hello" * 1000
            name = "cudart-llama-fixture/liba.so"
            with tarfile.open(path, "w:gz") as t:
                item = tarfile.TarInfo(name)
                item.size = len(data)
                t.addfile(item, io.BytesIO(data))
            raw = path.read_bytes()
            pin = hashlib.sha256(raw).hexdigest()
            checkpoint = root / "checkpoints"
            partial = d.advance(path, checkpoint, expected_chain="", chunk_bytes=1, expected_sha256=pin)
            args = dict(archive_bytes=len(raw), archive_sha256=pin, final_chain=partial["chain"],
                        final_index=0, member_name=name, member_bytes=len(data),
                        member_sha256=hashlib.sha256(data).hexdigest())
            with self.assertRaises(ValueError):
                m.first_member(path, checkpoint, **args)
            self.assertEqual(len(list(checkpoint.iterdir())), 1)
            final = d.advance(path, checkpoint, expected_chain=partial["chain"], expected_sha256=pin)
            args.update(final_index=1, final_chain=final["chain"])
            result = m.first_member(path, checkpoint, **args)
            self.assertTrue(result["member_provenance_verified"])
            self.assertFalse(result["full_inventory_verified"])
            self.assertEqual(result["member_bytes_hashed"], len(data))
            self.assertEqual(len(list(checkpoint.iterdir())), 2)
            bad = m.first_member(path, checkpoint, **{**args, "member_sha256": "0"*64})
            self.assertFalse(bad["member_provenance_verified"])
            stopped = m.first_member(path, checkpoint, **args, compressed_limit=1)
            self.assertFalse(stopped["member_provenance_verified"])
            self.assertEqual(stopped["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
