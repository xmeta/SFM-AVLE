"""Synthetic ELF metadata graph and fail-closed tests; no target execution."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_elf as p


def fixture(needed=(), soname=None, runpath=None, rpath=None):
    rows=[("NEEDED",f"Shared library: [{n}]") for n in needed]
    if soname is not None:
        rows.append(("SONAME",f"Library soname: [{soname}]"))
    if runpath is not None:
        rows.append(("RUNPATH",f"Library runpath: [{runpath}]"))
    if rpath is not None:
        rows.append(("RPATH",f"Library rpath: [{rpath}]"))
    rows.append(("NULL","0x0"))
    return ("ELF Header:\n  Class: ELF64\n  Data: 2's complement, little endian\n"
            "  Machine: Advanced Micro Devices X86-64\n  Type: DYN (Shared object file)\n"
            f"\nDynamic section at offset 0x1000 contains {len(rows)} entries:\n"
            +"".join(f" 0x0000000000000001 ({tag}) {v}\n" for tag,v in rows)).encode()


class ElfTest(unittest.TestCase):
    def test_parse(self):
        m=p.parse_readelf(fixture(["libc.so.6"],"liba.so","$ORIGIN"))
        self.assertEqual(m["needed"],["libc.so.6"])
        self.assertEqual(m["soname"],"liba.so")
        self.assertEqual(m["runpath"],"$ORIGIN")
        for bad in (fixture(["../liba.so"]),fixture(["libc.so.6"]*2),
                    fixture(runpath="/tmp"),fixture(runpath="$ORIGIN",rpath="$ORIGIN"),
                    fixture().replace(b"ELF64",b"ELF32"),fixture().replace(b"contains 1",b"contains 2"),
                    b"x"*(p.MAX_OUTPUT+1)):
            with self.assertRaises(ValueError):
                p.parse_readelf(bad)

    def graph(self, root, records, system=None, roots=None):
        for name in records:
            (root/name).write_bytes(b"\x7fELF"+b"x"*64)
        with patch.object(p,"bounded_readelf",side_effect=lambda path,*args:records[path.name]):
            return p.inspect_elfs(root,roots=list(records) if roots is None else roots,system=system or {})

    def test_graph(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=self.graph(Path(tmp),{"llama-server":fixture(["liba.so","libc.so.6"]),
                                        "liba.so":fixture(["libc.so.6"],"liba.so")},
                              {"libc.so.6":"SYSTEM-LIBC"})
            self.assertEqual(result["local_file_count"],2)
            self.assertEqual(len(result["edges"]),3)
            self.assertFalse(result["loader_closure_verified"])
            self.assertFalse(result["startup_authorized"])
            self.assertFalse(result["file_content_sha256_verified"])

    def test_unknown_ambiguous_and_inventory(self):
        scenarios=[
            ({"a":fixture(["unknown.so"])},{},None),
            ({"a":fixture(soname="same.so"),"b":fixture(soname="same.so")},{},None),
            ({"a":fixture(["liba.so"]),"b":fixture(soname="liba.so")},{},None),
            ({"a":fixture(soname="libc.so.6")},{"libc.so.6":"SYSTEM"},None),
            ({"a":fixture(),"b":fixture()},{},["a"]),
        ]
        for records,system,roots in scenarios:
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):
                    self.graph(Path(tmp),records,system,roots)

    def test_hardlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"a").write_bytes(b"\x7fELF")
            os.link(root/"a",root/"b")
            with patch.object(p,"bounded_readelf") as read:
                with self.assertRaises(ValueError):
                    p.inspect_elfs(root,roots=["a","b"],system={})
                read.assert_not_called()

    def test_link_and_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"a").write_bytes(b"\x7fELF")
            orig=Path.is_symlink
            with patch.object(Path,"is_symlink",lambda q:q==root/"a" or orig(q)):
                with self.assertRaises(ValueError):
                    p.inspect_elfs(root,roots=["a"],system={})
            with patch.object(p,"bounded_readelf",side_effect=TimeoutError):
                with self.assertRaises(TimeoutError):
                    p.inspect_elfs(root,roots=["a"],system={})
            with self.assertRaises(ValueError):
                p.inspect_elfs(root,roots=["a"]*44,system={})

    @unittest.skipUnless(os.name=="posix" and Path("/usr/bin/readelf").is_file() and
                         Path("/usr/bin/true").is_file(),"POSIX ELF transport unavailable")
    def test_real_readelf_transport(self):
        # Read existing host ELF metadata only. No compilation or target execution.
        import platform
        import time
        if platform.machine() != "x86_64":
            self.skipTest("x86-64 fixture required")
        target=Path("/usr/bin/true").resolve(strict=True)
        if target.stat().st_nlink != 1:
            self.skipTest("single-link fixture required")
        f,fp=p.r.open_regular(target)
        with f:
            raw=p.bounded_readelf(target,f,Path("/usr/bin/readelf"),time.monotonic()+10)
            p.r.unchanged(target,f,fp)
        result=p.parse_readelf(raw)
        self.assertEqual(result["elf_class"],"ELF64")
        self.assertEqual(result["machine"],"Advanced Micro Devices X86-64")


if __name__=="__main__":
    unittest.main()
