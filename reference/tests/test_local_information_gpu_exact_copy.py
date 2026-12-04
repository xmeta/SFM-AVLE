"""Small offline exact-copy fixtures; never touch a runtime."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_exact_copy as p


class ExactCopyTest(unittest.TestCase):
    def fixture(self,root):
        src=root/"canonical.so"
        data=bytes(range(251))*31
        src.write_bytes(data)
        return src,root/"new",data,dict(target_name="alias.so.12",sha256=hashlib.sha256(data).hexdigest(),size=len(data))

    def test_exact_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            result=p.exact_copy(src,out,**pins,max_bytes=3*len(data))
            target=out/pins["target_name"]
            self.assertEqual(target.read_bytes(),data)
            self.assertEqual(src.read_bytes(),data)
            self.assertNotEqual(src.stat().st_ino,target.stat().st_ino)
            self.assertEqual(target.stat().st_nlink,1)
            if os.name=="posix":
                self.assertEqual(target.stat().st_mode&0o7777,0o600)
            self.assertEqual(result["io"],{"source_read_bytes":len(data),"target_write_bytes":len(data),"target_readback_bytes":len(data)})
            self.assertTrue(result["independent_target_sha256_verified"])
            self.assertFalse(result["startup_authorized"])
            self.assertIsNone(result["official_archive_member_provenance"])
            self.assertEqual(p.r.strict_json((out/"complete.json").read_bytes()),result)
            with self.assertRaises(ValueError):
                p.exact_copy(src,out,**pins)

    def test_pins_budget_and_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            for kwargs in ({"max_bytes":3*len(data)-1},{"max_bytes":p.MAX_BYTES+1},
                           {"size":len(data)+1},{"target_name":"../bad"},{"target_name":"complete.json"}):
                with self.assertRaises(ValueError):
                    p.exact_copy(src,out,**{**pins,**kwargs})
                self.assertFalse(out.exists())

    def test_bad_digest_preserves_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            with self.assertRaisesRegex(ValueError,"source SHA256 mismatch"):
                p.exact_copy(src,out,**{**pins,"sha256":"0"*64})
            self.assertTrue((out/"intent.json").is_file())
            self.assertTrue((out/pins["target_name"]).is_file())
            self.assertFalse((out/"complete.json").exists())
            failure=p.r.strict_json((out/"failure.json").read_bytes())
            self.assertEqual(failure["stage"],"source-pin")
            self.assertFalse(failure["retry_automatic"])
            self.assertEqual(failure["io"]["target_readback_bytes"],0)
            with self.assertRaises(ValueError):
                p.exact_copy(src,out,**pins)

    def test_corrupt_target_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            original=os.write
            def corrupt(fd,view):
                return original(fd,b"X"*len(view))
            with patch.object(p.os,"write",side_effect=corrupt):
                with self.assertRaisesRegex(ValueError,"independent target SHA256"):
                    p.exact_copy(src,out,**pins)
            self.assertFalse((out/"complete.json").exists())
            self.assertEqual(p.r.strict_json((out/"failure.json").read_bytes())["stage"],"target-readback")

    def test_hardlink_and_symlink_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src,out,data,pins=self.fixture(root)
            original=Path.is_symlink
            with patch.object(Path,"is_symlink",lambda q:q==root or original(q)):
                with self.assertRaises(ValueError):
                    p.exact_copy(src,out,**pins)
            os.link(src,root/"hardlink")
            with self.assertRaises(ValueError):
                p.exact_copy(src,out,**pins)
            self.assertFalse(out.exists())

    def test_timeout_and_partial_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,out,data,pins=self.fixture(Path(tmp))
            original=os.write
            calls=0
            def partial(fd,view):
                nonlocal calls
                calls+=1
                if calls>1:
                    raise TimeoutError("synthetic")
                return original(fd,view[:1])
            with patch.object(p.os,"write",side_effect=partial):
                with self.assertRaises(TimeoutError):
                    p.exact_copy(src,out,**pins)
            failure=p.r.strict_json((out/"failure.json").read_bytes())
            self.assertEqual(failure["io"]["target_write_bytes"],1)
            self.assertFalse((out/"complete.json").exists())
            self.assertEqual((out/pins["target_name"]).stat().st_size,1)


if __name__=="__main__":
    unittest.main()
