"""Synthetic failed-prefix recovery, no runtime or model files."""
import hashlib
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_recover as p
from research.lojban_tavi import local_information_gpu_materialize as m


class RecoverTest(unittest.TestCase):
    def fixture(self,root):
        src=root/"source"
        data=bytes(range(251))*5
        src.write_bytes(data)
        old=root/"failed"
        kw={"sha256":hashlib.sha256(data).hexdigest(),"size":len(data)}
        chain=""
        for i in range(4):
            a=m.materialize(src,old,**kw,expected_chain=chain,max_bytes=387)
            chain=a["chain_sha256"]
        original=m.append_data
        def fail(path,fp,offset,data,deadline):
            original(path,fp,offset,b"X"*17,deadline)
            raise TimeoutError("synthetic fifth unit")
        with patch.object(m,"append_data",side_effect=fail):
            with self.assertRaises(TimeoutError):
                m.materialize(src,old,**kw,expected_chain=chain,max_bytes=387)
        return src,old,root/"recovered",data,{**kw,"committed_chain":chain}

    def test_recovery_and_native_journal_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,old,out,data,kw=self.fixture(Path(tmp))
            before={f.relative_to(old):f.read_bytes() for f in old.rglob("*") if f.is_file()}
            chain=""
            for i in range(12):
                result=p.recover(src,old,out,**kw,expected_chain=chain,max_bytes=64)
                chain=result["chain_sha256"]
                self.assertLessEqual(sum(result["invocation_io"].values()),256)
                self.assertEqual(result["prefix_sha256"],hashlib.sha256(data[:result["bytes"]]).hexdigest())
            self.assertEqual(result["status"],"RECOVERED-COMMITTED-PREFIX")
            self.assertEqual(result["bytes"],516)
            target=out/"materialized.partial"
            self.assertEqual(target.read_bytes(),data[:516])
            self.assertNotEqual(target.stat().st_ino,(old/"materialized.partial").stat().st_ino)
            self.assertNotEqual(target.stat().st_ino,src.stat().st_ino)
            self.assertFalse(result["uncommitted_fifth_adopted"])
            self.assertEqual(before,{f.relative_to(old):f.read_bytes() for f in old.rglob("*") if f.is_file()})
            # Existing locked materialize can continue a successfully recovered prefix.
            final=m.materialize(src,out,sha256=kw["sha256"],size=kw["size"],expected_chain=chain)
            self.assertEqual(final["sha256"],kw["sha256"])
            self.assertEqual(target.read_bytes(),data)

    def test_wrong_old_chain_or_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,old,out,data,kw=self.fixture(Path(tmp))
            with self.assertRaisesRegex(ValueError,"committed chain pin"):
                p.recover(src,old,out,**{**kw,"committed_chain":"0"*64},expected_chain="")
            self.assertFalse(out.exists())
            (old/"journal"/"000004-commit.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError,"journal census"):
                p.recover(src,old,out,**kw,expected_chain="")
            self.assertFalse(out.exists())

    def test_corrupt_old_prefix_blocks_and_preserves(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,old,out,data,kw=self.fixture(Path(tmp))
            old_target=old/"materialized.partial"
            with old_target.open("r+b") as f:
                f.write(b"Z")
            before=old_target.read_bytes()
            with self.assertRaisesRegex(ValueError,"committed bytes differ"):
                p.recover(src,old,out,**kw,expected_chain="",max_bytes=64)
            self.assertEqual(old_target.read_bytes(),before)
            self.assertTrue((out/"journal"/"000000-failure.json").is_file())
            self.assertFalse((out/"journal"/"000000-commit.json").exists())
            with self.assertRaisesRegex(ValueError,"interrupted"):
                p.recover(src,old,out,**kw,expected_chain="",max_bytes=64)

    def test_new_chain_cap_and_readback_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,old,out,data,kw=self.fixture(Path(tmp))
            with self.assertRaises(ValueError):
                p.recover(src,old,out,**kw,expected_chain="",max_bytes=p.MAX_BYTES+1)
            a=p.recover(src,old,out,**kw,expected_chain="",max_bytes=64)
            with self.assertRaisesRegex(ValueError,"new external chain pin"):
                p.recover(src,old,out,**kw,expected_chain="",max_bytes=64)
            original=m.append_data
            def corrupt(path,fp,offset,data,deadline):
                return original(path,fp,offset,b"Q"*len(data),deadline)
            with patch.object(m,"append_data",side_effect=corrupt):
                with self.assertRaisesRegex(ValueError,"new readback mismatch"):
                    p.recover(src,old,out,**kw,expected_chain=a["chain_sha256"],max_bytes=64)
            self.assertTrue((out/"journal"/"000001-failure.json").is_file())

    def test_old_hardlink_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            src,old,out,data,kw=self.fixture(Path(tmp))
            os.link(old/"materialized.partial",Path(tmp)/"hardlink")
            with self.assertRaises(ValueError):
                p.recover(src,old,out,**kw,expected_chain="")
            self.assertFalse(out.exists())


if __name__=="__main__":
    unittest.main()
