import io
import struct
import unittest
import os
import tempfile
from pathlib import Path
from unittest.mock import patch
from research.lojban_tavi import local_information_gpu_cuda_symbols as s


def fixture(provider=False):
    names=b"\0.shstrtab\0.dynstr\0.dynsym\0.gnu.version\0"
    strings=b"\0cudaMalloc\0cuInit\0cublasCreate_v2\0other\0"
    syms=bytes(24)
    for n,bind in ((b"cudaMalloc",1),(b"cuInit",2),(b"cublasCreate_v2",1),(b"other",1)):
        if provider and n==b"cuInit":
            continue
        syms+=struct.pack("<IBBHQQ",strings.index(n),bind<<4|2,0,1 if provider else 0,0,0)
    versions=struct.pack("<"+"H"*(len(syms)//24),0,*([1]*(len(syms)//24-1)))
    chunks=[names,strings,syms,versions]
    rows=[bytes(64)]
    pos=64
    for n,typ,data,link,entsize in zip((b".shstrtab",b".dynstr",b".dynsym",b".gnu.version"),(3,3,11,0x6fffffff),chunks,(0,0,2,3),(0,0,24,2)):
        rows.append(struct.pack("<IIQQQQIIQQ",names.index(n),typ,0,0,pos,len(data),link,0,1,entsize))
        pos+=len(data)
    hdr=struct.pack("<16sHHIQQQIHHHHHH",b"\x7fELF\x02\x01\x01",3,62,1,0,0,pos,0,64,0,0,64,len(rows),1)
    return hdr+b"".join(chunks)+b"".join(rows)


def parse(raw):
    return s.parse(s.elf.Reader(io.BytesIO(raw),len(raw)))


def versioned(provider=False, version=b"CUDA_12", soname=b"libcuda.so.1", hidden=False, malformed=False):
    need=b".gnu.version_d" if provider else b".gnu.version_r"
    ns=(b".shstrtab",b".dynstr",b".dynsym",b".gnu.version",need,b".dynamic")
    names=b"\0"+b"\0".join(ns)+b"\0"
    strings=b"\0cuInit\0"+version+b"\0"+soname+b"\0"
    v,f=strings.index(version),strings.index(soname)
    sym=bytes(24)+struct.pack("<IBBHQQ",1,0x12,0,1 if provider else 0,0,0)
    vs=struct.pack("<HH",0,2|(0x8000 if hidden else 0))
    if provider:
        record=struct.pack("<HHHHIII",1,0,2,1,0,20,0)+struct.pack("<II",v,0)
    else:
        record=struct.pack("<HHIII",1,1,f,16,0)+struct.pack("<IHHII",0,0,2,v,0)
    if malformed:
        record=record[:-1]
    dynamic=struct.pack("<qQqQ",14 if provider else 1,f,0,0)
    chunks=[names,strings,sym,vs,record,dynamic]
    rows=[bytes(64)]
    pos=64
    for n,typ,data,link,info,entsize in zip(ns,(3,3,11,0x6fffffff,0x6ffffffd if provider else 0x6ffffffe,6),chunks,(0,0,2,3,2,2),(0,0,1,0,1,0),(0,0,24,2,0,16)):
        rows.append(struct.pack("<IIQQQQIIQQ",names.index(n),typ,0,0,pos,len(data),link,info,1,entsize))
        pos+=len(data)
    hdr=struct.pack("<16sHHIQQQIHHHHHH",b"\x7fELF\x02\x01\x01",3,62,1,0,0,pos,0,64,0,0,64,len(rows),1)
    return hdr+b"".join(chunks)+b"".join(rows)


class SymbolTest(unittest.TestCase):
    def test_names_and_versions(self):
        c,p=parse(fixture()),parse(fixture(True))
        r=s.compare(c,[p])
        self.assertEqual(r["consumer_import_count"],3)
        self.assertEqual(r["matched_name_count"],2)
        self.assertEqual(r["missing_names"],[{"name":"cuInit","binding":"WEAK"}])
        self.assertIn(".gnu.version",r["consumer_version_sections"])
        self.assertFalse(r["symbol_versions_verified"])
        self.assertFalse(r["abi_verified"])

    def test_truncated_and_cap(self):
        from unittest.mock import patch
        raw=fixture()
        with self.assertRaises(ValueError):
            parse(raw[:-1])
        with patch.object(s.elf,"MAX_READ",64):
            with self.assertRaises(ValueError):
                parse(raw)

    def test_global_missing(self):
        c=parse(fixture())
        p=parse(fixture(True))
        p["exports"]=[]
        r=s.compare(c,[p])
        self.assertEqual(r["missing_global_count"],2)
        self.assertEqual(r["missing_weak_count"],1)

    def test_version_and_soname_binding(self):
        c=parse(versioned())
        for hidden in (False,True):
            r=s.compare(c,[parse(versioned(True,hidden=hidden))])
            self.assertEqual(r["qualified_matched_count"],1)
            self.assertFalse(r["actual_loader_verified"])
        for p in (versioned(True,version=b"CUDA_11"),versioned(True,soname=b"libother.so.1")):
            r=s.compare(c,[parse(p)])
            self.assertEqual(r["matched_name_count"],1)
            self.assertEqual(r["qualified_matched_count"],0)
            self.assertFalse(r["symbol_versions_verified"])

    def test_hidden_not_default(self):
        c=parse(fixture())
        p=parse(versioned(True,hidden=True))
        self.assertEqual(s.compare(c,[p])["qualified_matched_count"],0)
        self.assertEqual(s.compare(c,[parse(versioned(True))])["qualified_matched_count"],1)

    def test_bad_linked_records(self):
        for provider in (False,True):
            with self.assertRaises(ValueError):
                parse(versioned(provider,malformed=True))

    def test_system_provider_allowlist(self):
        with self.assertRaises(ValueError):
            s.inspect_system_provider(Path("arbitrary.so"))

    @unittest.skipUnless(hasattr(os,"O_NOFOLLOW") and hasattr(os,"O_NONBLOCK"),"Linux open flags")
    def test_system_provider_hardlink(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td).resolve()/"driver.so"
            p.write_bytes(versioned(True))
            os.link(p,p.with_name("alias.so"))
            with patch.object(s,"SYSTEM_PROVIDER",p):
                result=s.inspect_system_provider(p)
                self.assertEqual(result["provider_class"],"WSL-HOST-SYSTEM")
                self.assertFalse(result["isolated"])
                with self.assertRaises(ValueError):
                    s.inspect_system_provider(p.with_name("alias.so"))
                with self.assertRaises(ValueError):
                    s.inspect(p)

    def test_shared_verdef_aux(self):
        # Actual CUDA layout: two consecutive 20-byte Verdef headers
        # both refer to the same 8-byte Verdaux at offset 40.
        def header(index, aux, nxt):
            return struct.pack("<HHHHIII",1,0,index,1,0,aux,nxt)
        blob=header(1,40,20)+header(2,20,0)+struct.pack("<II",1,0)
        self.assertEqual(s.version_records(blob,2,False,lambda _: "CUDA_12"),
                         {1:"CUDA_12",2:"CUDA_12"})
        for bad in (header(1,20,20)+blob[20:],
                    header(1,44,20)+blob[20:],blob[:-1]):
            with self.assertRaises(ValueError):
                s.version_records(bad,2,False,lambda _: "CUDA_12")


if __name__=="__main__":
    unittest.main()
