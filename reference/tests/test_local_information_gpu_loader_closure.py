import unittest
import io
import struct
import tempfile
from pathlib import Path
from unittest.mock import patch
import sys
from research.lojban_tavi import local_information_gpu_loader_closure as c


def node(name,needed=(),rpath="ABSENT",runpath="ORIGIN",host=False):
    o=dict(filename=name,soname=name,needed=list(needed),rpath=rpath,runpath=runpath,
           unsupported_dynamic=[],dynamic_tables_sha256="0"*64,logical_read_bytes=100,
           source_bytes=1000,provider_class="WSL-HOST-SYSTEM" if host else "EXPLICIT-LOCAL-CANDIDATE",
           stat_pin_matched=False,stat_continuity=True)
    o["metadata_sha256"]=c.sha(o)
    return {"group":"host" if host else "flat","observation":o}


def resolve(inv):
    return c.resolve("root",inv,{i:r["observation"]["metadata_sha256"] for i,r in inv.items()})


class ClosureTest(unittest.TestCase):
    def test_program_dynamic_binding(self):
        data=bytearray(1024)
        strings=b'\0liba.so\0'
        tags=[(1,1),(5,0x400200),(10,len(strings)),(0x6ffffffb,0x800),(0,0)]
        struct.pack_into('<16sHHIQQQIHHHHHH',data,0,b'\x7fELF\x02\x01\x01'+b'\0'*9,3,62,1,0,64,0,0,64,56,2,64,3,0)
        struct.pack_into('<IIQQQQQQ',data,64,1,4,0,0x400000,0,len(data),len(data),4096)
        struct.pack_into('<IIQQQQQQ',data,120,2,4,256,0x400100,0,len(tags)*16,len(tags)*16,8)
        for i,(tag,value) in enumerate(tags):
            struct.pack_into('<qQ',data,256+i*16,tag,value)
        data[512:512+len(strings)]=strings
        sections={'':(0,)*10,'.dynamic':(0,6,0,0x400100,256,len(tags)*16,2,0,8,16),
                  '.dynstr':(0,3,0,0x400200,512,len(strings),0,0,1,0)}
        with patch.object(c.elf,'section_table',return_value=sections):
            result=c.parse(c.elf.Reader(io.BytesIO(data),len(data)))
            self.assertEqual(result['needed'],['liba.so'])
            self.assertEqual(result['unsupported_dynamic'],['UNSUPPORTED-DEFAULT-SEARCH-FLAG'])
            bad=bytearray(data); struct.pack_into('<Q',bad,128,257)
            with self.assertRaisesRegex(ValueError,'PT_DYNAMIC mismatch'):
                c.parse(c.elf.Reader(io.BytesIO(bad),len(bad)))
            bad=bytearray(data); struct.pack_into('<Q',bad,256+2*16+8,len(strings)+1)
            with self.assertRaisesRegex(ValueError,'DT_STRTAB/DT_STRSZ mismatch'):
                c.parse(c.elf.Reader(io.BytesIO(bad),len(bad)))

    def test_origin_then_host(self):
        inv={"root":node("server",["liba.so","libcuda.so.1"]),
             "a":node("liba.so"),"host":node("libcuda.so.1",host=True)}
        r=resolve(inv)
        self.assertEqual(r["status"],"STATIC-CANDIDATE-GRAPH-COMPLETE")
        self.assertEqual(r["unresolved_count"],0)
        self.assertFalse(r["static_closure_verified"])
        self.assertFalse(r["gnu_version_imports_verified"])
        self.assertFalse(r["abi_verified"])

    def test_missing_ambiguous_and_unsupported(self):
        inv={"root":node("server",["liba.so","libb.so"]),
             "a":node("liba.so"),"a2":node("liba.so")}
        r=resolve(inv)
        self.assertEqual((r["missing_count"],r["ambiguous_count"]),(1,1))
        inv["root"]=node("server",["liba.so"],runpath="UNSUPPORTED")
        self.assertEqual(resolve(inv)["unsupported_count"],1)

    def test_rpath_inheritance(self):
        inv={"root":node("server",["liba.so"],rpath="ORIGIN",runpath="ABSENT"),
             "a":node("liba.so",["libb.so"]),"b":node("libb.so")}
        self.assertEqual(resolve(inv)["unsupported_count"],1)
        inv["root"]=node("server",["liba.so"],rpath="UNSUPPORTED",runpath="ORIGIN")
        self.assertEqual(resolve(inv)["unresolved_count"],0)

    def test_pin_and_privacy(self):
        inv={"root":node("server")}
        with self.assertRaises(ValueError):
            c.resolve("root",inv,{"root":"0"*64})
        inv["root"]["observation"]["needed"]=["/private/path"]
        inv["root"]["observation"]["metadata_sha256"]=c.sha({k:v for k,v in inv["root"]["observation"].items() if k!="metadata_sha256"})
        with self.assertRaises(ValueError):
            resolve(inv)

    def test_host_scope(self):
        inv={"root":node("server",["libc.so.6","libmissing.so"])}
        r=resolve(inv)
        self.assertEqual([e["reason"] for e in r["edges"]],
                         ["HOST-POLICY-UNCHECKED","NO-EXPLICIT-CANDIDATE-IN-SEARCH-SCOPE"])
        inv["host-libc"]=node("libc.so.6",host=True)
        self.assertEqual(resolve(inv)["missing_count"],1)

    def test_cli_pinned_inventory(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td).resolve()
            source=base/"source"
            evidence=base/"evidence"
            public=base/"public"
            for d in (source,evidence,public):
                d.mkdir()
            candidate=source/"server"
            candidate.write_bytes(b"fixture")
            o=node("server")["observation"]
            o["stat_pin_matched"]=True
            o["metadata_sha256"]=c.sha({k:v for k,v in o.items() if k!="metadata_sha256"})
            spec={"candidates":{"root":{"path":str(candidate),"group":"flat","system":False,"expected_stat":{"synthetic":1}}},
                  "expected_pins":{"root":o["metadata_sha256"]},"flat_layout_sha256":None}
            inp=evidence/"inventory.json"
            inp.write_bytes(c.encoded(spec))
            out=public/"graph.json"
            def run(dest,pin):
                with patch.object(sys,"argv",["loader","--inventory",str(inp),"--inventory-sha256",pin,"--root","root","--output",str(dest)]), patch.object(c,"inspect",return_value=o):
                    return c.main()
            self.assertEqual(run(out,"0"*64),2)
            self.assertFalse(out.exists())
            self.assertEqual(run(source/"forbidden.json",c.sha(spec)),2)
            self.assertFalse((source/"forbidden.json").exists())
            self.assertEqual(run(public/".."/"source"/"forbidden.json",c.sha(spec)),2)
            self.assertFalse((source/"forbidden.json").exists())
            self.assertEqual(run(out,c.sha(spec)),0)
            raw=out.read_bytes()
            self.assertNotIn(str(base).encode(),raw)
            self.assertNotIn(b'"expected_stat"',raw)
            self.assertIn(b'"private_inventory_sha256"',raw)
            with self.assertRaises(ValueError):
                run(out,c.sha(spec))


if __name__=="__main__":
    unittest.main()
