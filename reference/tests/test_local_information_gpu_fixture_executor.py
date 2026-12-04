import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from research.lojban_tavi import local_information_gpu_fixture_executor as f


@unittest.skipUnless(os.name=="posix" and hasattr(os,"pread") and hasattr(os,"pwrite"),"Linux fixture only")
class FixtureExecutorTest(unittest.TestCase):
    def test_complete_pause_whole_and_owned_cleanup(self):
        result=f.exercise()
        done=result["completed"]
        self.assertEqual(done["confirmed_bytes"],sum(f.SIZES))
        self.assertEqual(done["whole_verified_files"],3)
        self.assertEqual(done["copy_logical_io"],4*sum(f.SIZES))
        self.assertEqual(done["whole_hash_logical_io"],2*sum(f.SIZES))
        self.assertTrue(result["owned_cleanup_confirmed"])
        self.assertEqual(done["actual_runtime_placement_credit"],0)
        self.assertFalse(result["real_transfer_authorized"])
        stop=result["interrupted"]
        self.assertTrue(stop["terminal"])
        self.assertEqual(stop["confirmed_bytes"],0)
        self.assertEqual(stop["unconfirmed_reserved_bytes"],f.UNIT)
        self.assertTrue(result["retry_refused"])

    def test_bad_pin_budget_and_capacity_no_intent(self):
        x=f.Fixture()
        try:
            before=x.chain
            for kwargs in ({"payload_limit":1},{"logical_io_limit":1},{"seconds":21}):
                with self.assertRaises(ValueError):
                    x.advance(before,f.NAMES[0],**kwargs)
            with self.assertRaises(ValueError):
                x.advance("0"*64,f.NAMES[0])
            with patch.object(f.os,"fstatvfs",return_value=SimpleNamespace(f_bavail=0,f_frsize=4096)):
                with self.assertRaises(ValueError):
                    x.advance(before,f.NAMES[0])
            self.assertEqual(x.chain,before)
            self.assertEqual(x.io,0)
            self.assertEqual(x.report()["confirmed_bytes"],0)
        finally:
            self.assertTrue(x.close())

    def test_corrupted_journal_and_source_refused(self):
        for which in ("record","source"):
            x=f.Fixture()
            try:
                path=x.root/(next(iter(x.records)) if which=="record" else "src-"+f.NAMES[0])
                with path.open("r+b") as out:
                    out.write(b"!")
                    out.flush()
                    os.fsync(out.fileno())
                with self.assertRaises(ValueError):
                    x.advance(x.chain,f.NAMES[0])
                self.assertEqual(x.io,0)
            finally:
                self.assertTrue(x.close())

    def test_link_mode_and_distinct_inodes(self):
        x=f.Fixture()
        try:
            ids=[f.inode(row[key]) for row in x.files.values() for key in ("source","target")]
            self.assertEqual(len(ids),len(set(ids)))
            self.assertEqual(x.files[f.NAMES[1]]["sha256"],x.files[f.NAMES[2]]["sha256"])
            src=x.root/("src-"+f.NAMES[0])
            link=x.root/"fixture-test-link"
            os.link(src,link)
            try:
                with self.assertRaises(ValueError):
                    x.advance(x.chain,f.NAMES[0])
                self.assertEqual(x.io,0)
            finally:
                link.unlink()
            src.chmod(0o700)
            try:
                with self.assertRaisesRegex(ValueError,"ownership/mode/link"):
                    x._stat("src-"+f.NAMES[0])
            finally:
                src.chmod(0o600)
        finally:
            self.assertTrue(x.close())

    def test_failed_readback_terminal_no_retry(self):
        x=f.Fixture()
        real=f.os.pread
        try:
            def corrupt(fd,n,at):
                raw=real(fd,n,at)
                # Corrupt the range read, not the journal metadata.
                if n==f.UNIT and os.fstat(fd).st_ino==x.files[f.NAMES[0]]["target"]["ino"]:
                    return b"!" + raw[1:]
                return raw
            with patch.object(f.os,"pread",side_effect=corrupt):
                with self.assertRaises(ValueError):
                    x.advance(x.chain,f.NAMES[0])
            self.assertTrue(x.terminal)
            self.assertEqual(x.report()["confirmed_bytes"],0)
            self.assertEqual(x.report()["unconfirmed_reserved_bytes"],f.UNIT)
            with self.assertRaises(ValueError):
                x.advance(x.chain,f.NAMES[0])
        finally:
            self.assertTrue(x.close())

    def test_hash_phase_cannot_precede_complete_range(self):
        x=f.Fixture()
        try:
            with self.assertRaises(ValueError):
                x.verify_whole(x.chain,f.NAMES[0])
            x.advance(x.chain,f.NAMES[0])
            with self.assertRaises(ValueError):
                x.verify_whole(x.chain,f.NAMES[0])
            x.advance(x.chain,f.NAMES[0])
            with self.assertRaises(ValueError):
                x.verify_whole(x.chain,f.NAMES[0],logical_io_limit=1)
            x.verify_whole(x.chain,f.NAMES[0])
            x._verify(x.chain)
            self.assertEqual(x.report()["whole_verified_files"],1)
        finally:
            self.assertTrue(x.close())
