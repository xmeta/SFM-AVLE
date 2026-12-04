import hashlib
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
import platform
import ctypes.util

from research.lojban_tavi import local_information_gpu_archive as a
from research.lojban_tavi import local_information_gpu_digest as d


class ArchivePrefixTest(unittest.TestCase):
    def fixture(self, root, entries):
        path = root.joinpath("fixture.tar.gz")
        with tarfile.open(path, "w:gz") as t:
            for name, data in entries:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
        raw = path.read_bytes()
        return path, dict(expected_size=len(raw), expected_sha256=hashlib.sha256(raw).hexdigest())

    def test_regular_bytes_not_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            p, kw = self.fixture(Path(d), [("runtime/liba.so", b"abc"), ("runtime/server", b"xyz")])
            r = a.scan_prefix(p, **kw)
            self.assertEqual([v["sha256"] for v in r["members"]],
                             [hashlib.sha256(b).hexdigest() for b in (b"abc", b"xyz")])
            self.assertFalse(r["archive_sha256_verified"])
            self.assertIsNone(r["official_member_provenance"])
            self.assertFalse(r["startup_authorized"])

    def test_decompression_budget_and_member_limit(self):
        with tempfile.TemporaryDirectory() as d:
            p, kw = self.fixture(Path(d), [("a", b"x" * (2*a.MIB)), ("b", b"b")])
            r = a.scan_prefix(p, **kw, decompressed_limit=8192)
            self.assertEqual(r["status"], "BYTE-BUDGET-STOP")
            self.assertLessEqual(r["decompressed_bytes_read"], 8192)
            self.assertIsNone(r["members"][0]["sha256"])
            r = a.scan_prefix(p, **kw, member_limit=1)
            self.assertEqual(r["status"], "MEMBER-BUDGET-STOP")
            self.assertEqual(len(r["members"]), 1)

    def test_unsafe_and_duplicate_names(self):
        for entries in ([("/".join(("a", "..", "b")), b"x")], [("a", b"x"), ("a", b"y")]):
            with tempfile.TemporaryDirectory() as d:
                p, kw = self.fixture(Path(d), entries)
                r = a.scan_prefix(p, **kw)
                self.assertEqual(r["status"], "BLOCKED")
                self.assertFalse(r["full_inventory_verified"])

    def test_compressed_limit_and_size(self):
        with tempfile.TemporaryDirectory() as d:
            p, kw = self.fixture(Path(d), [("a", b"abc")])
            r = a.scan_prefix(p, **kw, compressed_limit=1)
            self.assertEqual(r["status"], "BYTE-BUDGET-STOP")
            self.assertLessEqual(r["compressed_bytes_read"], 1)
            with self.assertRaises(ValueError):
                a.scan_prefix(p, **{**kw, "expected_size": 1})

    @unittest.skipUnless(platform.system() == "Linux" and platform.machine() == "x86_64"
                         and ctypes.util.find_library("crypto") == "libcrypto.so.3",
                         "Linux x86_64 OpenSSL 3 ABI")
    def test_bind_only_completed_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            p, kw = self.fixture(root, [("a", b"abc")])
            scan = root.joinpath("scan.json")
            a.resume.exclusive(scan, a.scan_prefix(p, **kw))
            pin = a.resume.digest(scan.read_bytes())
            checkpoints = root.joinpath("checkpoints")
            partial = d.advance(p, checkpoints, expected_chain="", chunk_bytes=1,
                                expected_sha256=kw["expected_sha256"])
            args = dict(scan_pin=pin, digest_root=checkpoints, final_chain=partial["chain"],
                        final_index=0, **kw)
            with self.assertRaises(ValueError):
                a.bind_prefix(p, scan, **args)
            self.assertEqual(len(list(checkpoints.iterdir())), 1)
            final = d.advance(p, checkpoints, expected_chain=partial["chain"],
                              expected_sha256=kw["expected_sha256"])
            args.update(final_chain=final["chain"], final_index=1)
            result = a.bind_prefix(p, scan, **args)
            self.assertTrue(result["archive_sha256_verified"])
            self.assertEqual(result["verified_members"][0]["sha256"], hashlib.sha256(b"abc").hexdigest())
            self.assertFalse(result["full_inventory_verified"])
            self.assertEqual(len(list(checkpoints.iterdir())), 2)
            with self.assertRaises(ValueError):
                a.bind_prefix(p, scan, **{**args, "scan_pin": "0"*64})
            p.write_bytes(p.read_bytes() + b"x")
            with self.assertRaises(ValueError):
                a.bind_prefix(p, scan, **args)


if __name__ == "__main__":
    unittest.main()
