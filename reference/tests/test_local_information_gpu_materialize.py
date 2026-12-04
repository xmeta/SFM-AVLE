"""Small synthetic-only materialization regression tests."""
import hashlib
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_materialize as p


class MaterializeTest(unittest.TestCase):
    def test_sha256(self):
        for n in (0,1,55,56,63,64,65,127,128,129,1025):
            data=bytes(i%251 for i in range(n))
            state,tail=p.INITIAL,b""
            for i in range(0,n,17):
                state,tail=p.update(state,tail,data[i:i+17],time.monotonic()+10)
            self.assertEqual(p.final_digest(state,tail,n),hashlib.sha256(data).hexdigest())

    def fixture(self,root):
        data=bytes(i%251 for i in range(513))
        src=root/"source"
        src.write_bytes(data)
        return src,root/"new",data,{"sha256":hashlib.sha256(data).hexdigest(),"size":len(data)}

    def test_resume_exact_and_no_rehash(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            a=p.materialize(src,out,**pins,max_bytes=387,expected_chain="")
            self.assertEqual(a["bytes"],129)
            self.assertFalse((out/"complete.json").exists())
            with patch.object(p,"update",wraps=p.update) as update:
                b=p.materialize(src,out,**pins,max_bytes=387,expected_chain=a["chain_sha256"])
                update.assert_called_once()
                self.assertEqual(update.call_args.args[2],data[129:258])
            self.assertEqual(b["bytes"],258)
            c=p.materialize(src,out,**pins,max_bytes=387,expected_chain=b["chain_sha256"])
            final=p.materialize(src,out,**pins,max_bytes=387,expected_chain=c["chain_sha256"])
            self.assertEqual(final["sha256"],pins["sha256"])
            self.assertEqual((out/"materialized.partial").read_bytes(),data)
            self.assertEqual(final["bytes"],len(data))
            self.assertFalse(final["startup_authorized"])
            self.assertFalse(final["full_runtime_identity_verified"])
            self.assertIsNone(final["official_archive_member_provenance"])
            self.assertNotEqual(src.stat().st_ino,(out/"materialized.partial").stat().st_ino)
            with patch.object(p,"update",side_effect=AssertionError("no rehash")):
                reread=p.materialize(src,out,**pins,expected_chain=final["chain_sha256"])
                self.assertEqual(reread,{**final,"invocation_io":{"source_read_bytes":0,"target_write_bytes":0,"target_readback_bytes":0}})
            self.assertEqual(src.read_bytes(),data)

    def test_wrong_pin_preserves_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            pins["sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"final SHA256"):
                p.materialize(src,out,**pins,expected_chain="")
            self.assertTrue((out/"journal"/"000000-intent.json").exists())
            self.assertFalse((out/"complete.json").exists())
            with self.assertRaisesRegex(ValueError,"interrupted"):
                p.materialize(src,out,**pins,expected_chain="")

    def test_partial_crash_blocks_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            with patch.object(p,"append_data",side_effect=TimeoutError):
                with self.assertRaises(TimeoutError):
                    p.materialize(src,out,**pins,max_bytes=64,expected_chain="")
            with patch.object(p,"update",side_effect=AssertionError("no retry")):
                with self.assertRaisesRegex(ValueError,"interrupted"):
                    p.materialize(src,out,**pins,max_bytes=64,expected_chain="")

    def test_source_target_mutation(self):
        for which in ("source","target"):
            with tempfile.TemporaryDirectory() as tmp:
                src,out,data,pins=self.fixture(Path(tmp))
                a=p.materialize(src,out,**pins,max_bytes=64,expected_chain="")
                target=src if which=="source" else out/"materialized.partial"
                target.write_bytes(b"X"*target.stat().st_size)
                with self.assertRaises(ValueError):
                    p.materialize(src,out,**pins,max_bytes=64,expected_chain=a["chain_sha256"])

    def test_caps_and_hardlink(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,out,data,pins=self.fixture(root)
            with self.assertRaises(ValueError):
                p.materialize(src,out,**pins,max_bytes=p.MAX_BYTES+1,expected_chain="")
            self.assertFalse(out.exists())
            os.link(src,root/"hardlink")
            with self.assertRaises(ValueError):
                p.materialize(src,out,**pins,expected_chain="")

    def test_missing_complete_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            a=p.materialize(src,out,**pins,expected_chain="")
            (out/"complete.json").unlink()
            with self.assertRaisesRegex(ValueError,"marker absent"):
                p.materialize(src,out,**pins,expected_chain=a["chain_sha256"])

    def test_chain_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            with self.assertRaises(ValueError):
                p.materialize(src,out,**pins,expected_chain="0"*64)
            self.assertFalse(out.exists())
            a=p.materialize(src,out,**pins,expected_chain="",max_bytes=100)
            self.assertEqual(a["bytes"],33)
            self.assertEqual(sum(a["invocation_io"].values()),99)
            for bad in ("","0"*64):
                with self.assertRaisesRegex(ValueError,"chain pin mismatch"):
                    p.materialize(src,out,**pins,expected_chain=bad)
            final=p.materialize(src,out,**pins,expected_chain=a["chain_sha256"])
            self.assertFalse(final["independent_final_file_hash_verified"])
            with self.assertRaisesRegex(ValueError,"chain pin mismatch"):
                p.materialize(src,out,**pins,expected_chain=a["chain_sha256"])

    def test_readback_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            original=p.append_data
            def corrupt(path,fp,offset,data,deadline):
                return original(path,fp,offset,b"X"*len(data),deadline)
            with patch.object(p,"append_data",side_effect=corrupt):
                with self.assertRaisesRegex(ValueError,"readback mismatch"):
                    p.materialize(src,out,**pins,expected_chain="",max_bytes=99)
            failure=p.r.strict_json((out/"journal"/"000000-failure.json").read_bytes())
            self.assertEqual(failure,{"stage":"readback","type":"ValueError","retry_automatic":False})
            self.assertFalse((out/"journal"/"000000-commit.json").exists())
            with self.assertRaisesRegex(ValueError,"interrupted"):
                p.materialize(src,out,**pins,expected_chain="")


if __name__=="__main__":
    unittest.main()
