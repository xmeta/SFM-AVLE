"""Synthetic native SHA256 regression; never uses runtime/model inputs."""
import hashlib
import platform
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_native_materialize as n
from research.lojban_tavi import local_information_gpu_materialize as m


class NativeTest(unittest.TestCase):
    def test_locked_parent(self):
        self.assertEqual(hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest(),
                         "53edcb6cafc9fb7ebe2b19384f6a97c1afce435fbe78e50665b162a0e6ebe6a6")

    def test_failure_closed_and_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"new"
            with patch.object(n,"OpenSSLBackend",side_effect=OSError("unavailable")),patch.object(n,"_materialize") as run:
                with self.assertRaises(OSError):
                    n.materialize(Path(tmp)/"src",out,sha256="0"*64,size=1,expected_chain="")
                run.assert_not_called()
                self.assertFalse(out.exists())
            with patch.object(n,"OpenSSLBackend") as backend:
                with self.assertRaises(ValueError):
                    n.materialize(None,out,sha256="0"*64,size=1,expected_chain="",max_bytes=n.MAX_BYTES+1)
                backend.assert_not_called()

    def test_backend_failure_after_intent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"src"
            src.write_bytes(b"sample"*20)
            kw=dict(sha256=hashlib.sha256(src.read_bytes()).hexdigest(),size=120,expected_chain="")
            with patch.object(n,"OpenSSLBackend") as backend:
                backend.return_value.update.side_effect=ValueError("native update failed")
                with self.assertRaisesRegex(ValueError,"native update failed"):
                    n.materialize(src,root/"out",**kw)
            self.assertTrue((root/"out"/"journal"/"000000-failure.json").exists())
            self.assertFalse((root/"out"/"complete.json").exists())
            with self.assertRaisesRegex(ValueError,"interrupted"):
                m.materialize(src,root/"out",**kw)

    @unittest.skipUnless(platform.system()=="Linux" and platform.machine()=="x86_64","Linux native ABI required")
    def test_native_boundary_and_mixed_resume(self):
        backend=n.OpenSSLBackend()
        data=bytes(range(251))*9
        for chunks in ((1,63,65,127),(55,56,57),(64,128,1024)):
            state,tail=m.INITIAL,b""
            offset=0
            for k in chunks:
                fragment=data[offset:offset+k]
                deadline=time.monotonic()+10
                expected=m.update(state,tail,fragment,deadline)
                state,tail=backend.update(state,tail,fragment,deadline)
                self.assertEqual((state,tail),expected)
                offset+=len(fragment)
                self.assertEqual(m.final_digest(state,tail,offset),hashlib.sha256(data[:offset]).hexdigest())
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"src"
            src.write_bytes(data)
            out=root/"out"
            kw=dict(sha256=hashlib.sha256(data).hexdigest(),size=len(data))
            a=m.materialize(src,out,**kw,expected_chain="",max_bytes=387)
            b=n.materialize(src,out,**kw,expected_chain=a["chain_sha256"],max_bytes=501)
            final=m.materialize(src,out,**kw,expected_chain=b["chain_sha256"])
            self.assertEqual(final["sha256"],kw["sha256"])
            self.assertEqual((out/"materialized.partial").read_bytes(),data)
            self.assertFalse(final["independent_final_file_hash_verified"])
            self.assertFalse(final["startup_authorized"])


if __name__=="__main__":
    unittest.main()
