"""Offline unit checks for isolation and static runtime identity; no launch."""
import io
import tarfile
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research.lojban_tavi import local_information_gpu_runtime as r


class RuntimeTests(unittest.TestCase):
    def test_archive_exact_regular_and_alias(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            archive=root/"fixture.tar.gz"
            out=root/"out"
            out.mkdir()
            with tarfile.open(archive,"w:gz") as f:
                m=tarfile.TarInfo("llama/liba.so.1")
                m.size=3
                f.addfile(m,io.BytesIO(b"abc"))
                m=tarfile.TarInfo("llama/liba.so")
                m.type=tarfile.SYMTYPE
                m.linkname="liba.so.1"
                f.addfile(m)
            rec=r.archive_selection(archive,out,{"liba.so","liba.so.1"},6)
            self.assertEqual(rec["liba.so"],rec["liba.so.1"])
            self.assertEqual((out/"liba.so").read_bytes(),b"abc")
            self.assertFalse((out/"liba.so").is_symlink())
            with self.assertRaises(FileExistsError):
                r.archive_selection(archive,out,{"liba.so","liba.so.1"},6)

    def test_archive_rejects_escape_and_missing(self):
        for name in ("../escape","/absolute"):
            with self.subTest(name=name),tempfile.TemporaryDirectory() as td:
                root=Path(td); out=root/"out"; out.mkdir(); a=root/"a.tar.gz"
                with tarfile.open(a,"w:gz") as f:
                    m=tarfile.TarInfo(name); m.size=1; f.addfile(m,io.BytesIO(b"x"))
                with self.assertRaises(ValueError):
                    r.archive_selection(a,out,{"liba.so"},10)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); out=root/"out"; out.mkdir(); a=root/"a.tar.gz"
            with tarfile.open(a,"w:gz") as f:
                m=tarfile.TarInfo("liba.so"); m.type=tarfile.SYMTYPE; m.linkname="../libb.so"; f.addfile(m)
            with self.assertRaises(ValueError):
                r.archive_selection(a,out,{"liba.so"},10)

    def test_ldd_strict(self):
        s="linux-vdso.so.1 (0x123)\nliba.so => /tmp/runtime/liba.so (0x123)\n/lib64/ld-linux-x86-64.so.2 (0x456)\n"
        self.assertEqual(set(r.parse_ldd(s)),{"liba.so","ld-linux-x86-64.so.2"})
        for s in ("liba.so => not found","garbage","", "liba.so => /tmp/a (0x1)\nliba.so => /tmp/b (0x2)"):
            with self.subTest(s=s),self.assertRaises(ValueError):
                r.parse_ldd(s)

    def test_loader_env_isolation(self):
        with tempfile.TemporaryDirectory() as td:
            env=r.process_environment(Path(td))
            self.assertEqual(set(env),{"PATH","LANG","LD_LIBRARY_PATH"})
            self.assertEqual(env["LD_LIBRARY_PATH"],str(Path(td).resolve())+":"+str(r.DRIVER_DIR))

    def test_pins_fail_before_loader(self):
        with patch.object(r,"static_dependencies") as dep:
            with self.assertRaises(ValueError):
                r.verify_identity({"status":"STATIC-VERIFIED"},Path("model"),Path("server"),Path("runtime"))
            dep.assert_not_called()


if __name__=="__main__":
    unittest.main()
